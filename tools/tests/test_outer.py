#!/usr/bin/env python3
"""P1-X49 外环自测：假的登记、结果、接缝记录、源码、gh 和 git 历史。"""
import copy
import hashlib
import importlib.util
import shutil
import types
import json
import os
import pathlib
import re
import runpy
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve()
TOOLS = HERE.parent.parent
REPO = TOOLS.parent
OUTER = TOOLS / "outer.py"
PLAN = TOOLS / "plan.py"
GATE = TOOLS / "gate.py"
CHECK_PATHS = TOOLS / "check_paths.py"
CHECK_TDD = TOOLS / "check_tdd.py"
NIGHTLY = REPO / ".github" / "workflows" / "nightly.yml"
GIT_ID = ["-c", "user.name=test", "-c", "user.email=test@example.com"]

STAGES = ["0", "1", "2A", "2B", "3", "4", "5"]


def git(root, *args):
    return subprocess.run(["git", *GIT_ID, *args], cwd=root, capture_output=True, text=True)


def write(root, rel, text="x\n"):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def outer_mod():
    if not OUTER.is_file():
        raise ImportError(f"missing {OUTER}")
    return runpy.run_path(str(OUTER))


def run_outer(root, *args, env=None):
    if not OUTER.is_file():
        return subprocess.CompletedProcess(args, 127, "", "outer.py: No such file or directory")
    e = dict(os.environ)
    e.pop("OA_SEAM_LOG", None)
    if env:
        e.update(env)
    return subprocess.run([sys.executable, "-I", str(OUTER), "--root", str(root), *args],
                          capture_output=True, text=True, env=e)


def run_plan(root, *args, env=None):
    return subprocess.run([sys.executable, "-I", str(PLAN), *args, "--root", str(root)],
                          capture_output=True, text=True, env=env)


def mkcase(name="a_case", **kw):
    c = dict(name=name, kind="ok", given="g", when="w", then="确定的结果", where="self:tools/plan.py check")
    c.update(kw)
    return c


def mkcard(i, **kw):
    stage = kw.pop("stage", "1")
    cases = kw.pop("cases", [mkcase()])
    fields = {
        "id": i, "title": "t", "stage": stage, "tier": "normal", "size": "S", "what": "do it",
        "owns": [], "edits": [], "tests": [], "after": [], "covers": [], "read": [],
        "cases": cases, "red_cmd": "true", "green_cmd": "true",
        "contract": {"accept": "a", "reject": "b", "groups": [[1]], "bad_samples": []},
    }
    fields.update(kw)
    if "how" not in kw:
        fields["how"] = {
            "say": "做点真事让人用", "use": [], "change": [], "write": [],
            "steps": [{"do": "用 `tools/plan.py` 做事，产出结果", "green": [c["name"] for c in cases]}],
            "red": f"{cases[0]['name']} 先红",
        }
    return fields


def init_repo(root, files, merged=(), branch=None, base_subject="base", extra_commits=None):
    root = pathlib.Path(root)
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-b", "main")
    for rel, text in files.items():
        write(root, rel, text)
    git(root, "add", ".")
    git(root, "commit", "-m", base_subject)
    for m in merged:
        write(root, f"merged-{m}.txt", m + "\n")
        git(root, "add", ".")
        git(root, "commit", "-m", f"[{m}] merged")
    for subject, body, changes in (extra_commits or []):
        for rel, text in (changes or {}).items():
            write(root, rel, text)
        git(root, "add", ".")
        git(root, "commit", "--allow-empty", "-m", subject, "-m", body)
    if branch:
        git(root, "checkout", "-b", branch)
    git(root, "update-ref", "refs/remotes/origin/main", "main")
    return root


def registry(entries, blocks=None, pieces=None, no_block=None, tables=None, areas=None):
    return {
        "说明": "test registry",
        "blocks": blocks if blocks is not None else [
            {"id": "books", "name": "账", "line": "账", "floor": "底", "does": "d", "gives": "g", "takes": "t", "cards": ["P15-L03", "P15-L07", "P15-L08", "P15-L13"]},
            {"id": "graph", "name": "图", "line": "图", "floor": "上", "does": "d", "gives": "g", "takes": "t", "cards": ["P15-F01", "P15-F02", "P15-F03", "P15-F04", "P15-F05"]},
            {"id": "permit", "name": "放行", "line": "边界", "floor": "底", "does": "d", "gives": "g", "takes": "t", "cards": ["P15-P01", "P15-P02", "P15-P03", "P15-P04"]},
            {"id": "packs", "name": "装东西", "line": "装配", "floor": "上", "does": "d", "gives": "g", "takes": "t", "cards": ["P15-T37"]},
        ],
        "pieces": pieces if pieces is not None else [
            {"id": "books-1", "block": "books", "stage": "1", "cards": ["P15-L03", "P15-L07", "P15-L08", "P15-L13"], "needs": []},
            {"id": "graph-1", "block": "graph", "stage": "1", "cards": ["P15-F01", "P15-F02", "P15-F03", "P15-F04", "P15-F05"], "needs": []},
            {"id": "permit-1", "block": "permit", "stage": "1", "cards": ["P15-P01", "P15-P02", "P15-P03", "P15-P04"], "needs": []},
            {"id": "packs-3", "block": "packs", "stage": "3", "cards": ["P15-T37"], "needs": []},
        ],
        "no_block": no_block if no_block is not None else [],
        "areas": areas if areas is not None else {
            "runner": ["crates/agent-runner/src/db/*", "crates/agent-runner/src/task/*"],
            "ledger": ["crates/agent-runner/src/budget/*", "crates/agent-runner/src/approve/*"],
            "verify": ["crates/agent-runner/src/verify/*"],
            "box": ["crates/agent-std/src/env/*"],
        },
        "tables": tables if tables is not None else {"asks": "ledger"},
        "outer": entries,
    }


def entry(name, *, block="books", stage="1", card="P15-X33", by=("P15-L07",), level="joint", **kw):
    e = {"name": name, "level": level, "block": block, "stage": stage, "card": card,
         "real": ["ledger"], "by": list(by), "given": "g", "when": "w", "then": "t", "why": "w"}
    e.update(kw)
    return e


def tasks_file(root, name, cards):
    write(root, f"docs/tasks/{name}", json.dumps({"tasks": cards}, ensure_ascii=False))


def blocks_file(root, reg):
    write(root, "docs/tasks/blocks.json", json.dumps(reg, ensure_ascii=False))


def head(root):
    return git(root, "rev-parse", "HEAD").stdout.strip()


def tree(root):
    return git(root, "rev-parse", "HEAD^{tree}").stdout.strip()


def results(root, tests, *, system="linux", commit=None, tree_sha=None, run=1, generation=1):
    if isinstance(tests, dict):
        tests = [{"name": k, **v} if isinstance(v, dict) else
                 {"name": k, "status": v, "output": ""} for k, v in tests.items()]
    return {"commit": commit or head(root), "tree": tree_sha or tree(root), "system": system,
            "run": run, "generation": generation, "tests": tests}


def write_results(root, rel, data):
    return write(root, rel, json.dumps(data, ensure_ascii=False))


def outer_repo(tmp, entries, cards, *, merged=(), branch=None, extra=None, files=None, reg_kw=None):
    root = pathlib.Path(tmp) / "r"
    base = {
        "docs/tasks/frozen.json": json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}),
        "docs/tasks/phase0.json": json.dumps({"tasks": [{
            "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L", "owns": [],
            "creates": ["**"], "tests": [], "read": [], "needs_real": [], "cases": [],
            "red_cmd": "true", "green_cmd": "true"}]}),
        "docs/tasks/blocks.json": json.dumps(registry(entries, **(reg_kw or {})), ensure_ascii=False),
        "docs/tasks/p15-1-x.json": json.dumps({"tasks": cards}, ensure_ascii=False),
    }
    base.update(files or {})
    init_repo(root, base, merged=merged, branch=branch)
    if extra:
        for rel, text in extra.items():
            write(root, rel, text)
    return root


def outer_cards():
    return [
        mkcard("P15-L07", stage="1"),
        mkcard("P15-L08", stage="1"),
        mkcard("P15-L03", stage="1"),
        mkcard("P15-L13", stage="1"),
        mkcard("P15-R12", stage="1", owns=["crates/agent-runner/src/db/x.rs"]),
        mkcard("P15-R05", stage="1", owns=["crates/agent-runner/src/db/y.rs"]),
        mkcard("P15-M20", stage="2B"),
        mkcard("P15-X33", stage="1", kind="outer", os=["linux", "macos", "windows"]),
        mkcard("P15-X32", stage="1", kind="outer", os=["linux", "macos", "windows"]),
        mkcard("P15-T01", stage="1"),
    ]


def make_red(root, name, output="assertion failed", status="failed", commit=None, system="linux", **kw):
    rel = f"target/outer/results-{system}.json"
    data = results(root, [{"name": name, "status": status, "output": output, **kw}],
                   system=system, commit=commit)
    write_results(root, rel, data)
    return rel


def seam_file(root, name, lines):
    d = pathlib.Path(root) / "target/seam"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{name}.log"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return d


class OuterGateCase1To10(unittest.TestCase):
    def test_due_check_still_red_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("a", by=["P15-L07", "P15-L08"])], outer_cards(),
                              merged=["P15-L07"], branch="task/P15-L08")
            rfile = make_red(root, "a")
            r = run_outer(root, "gate", "--results", str(root / rfile))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn('P15-L08 was to turn "a" green; it is still red', out)
            # results from another tree are refused
            bad = results(root, [{"name": "a", "status": "passed", "output": ""}], tree_sha="0" * 40)
            write_results(root, rfile, bad)
            r = run_outer(root, "gate", "--results", str(root / rfile))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("different tree", (r.stdout + r.stderr).lower())
            # when both providers are merged, missing results for this tree/platform is blocked
            root2 = outer_repo(pathlib.Path(tmp) / "2", [entry("a", by=["P15-L07", "P15-L08"])],
                               outer_cards(), merged=["P15-L07", "P15-L08"], branch="task/P15-L08")
            write_results(root2, "target/outer/results-linux.json",
                          results(root2, [{"name": "a", "status": "passed", "output": ""}]))
            git(root2, "checkout", "-b", "task/P15-L13")
            write(root2, "next.txt", "x\n")
            git(root2, "add", ".")
            git(root2, "commit", "-m", "[P15-L13] move on")
            # results now for another commit
            r = run_outer(root2, "gate", "--results", str(root2 / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("these results are for", r.stdout + r.stderr)
            # late/nightly/hand never count toward PR green
            root3 = outer_repo(pathlib.Path(tmp) / "3",
                               [entry("night", on=["nightly"], by=[])], outer_cards(),
                               merged=["P15-X33"], branch="task/P15-L07")
            write_results(root3, "target/outer/results-linux.json", results(root3, {}))
            r = run_outer(root3, "gate", "--results", str(root3 / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("judged nightly", r.stdout + r.stderr)

    def test_check_not_due_yet_may_be_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", by=["P15-L07", "P15-L08"], stage="1")]
            for i in range(3):
                es.append(entry(f"g{i}", by=["P15-L03"], stage="1"))
            for i in range(5):
                es.append(entry(f"w{i}", by=[f"P15-Z{i:02d}"], stage="1"))
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L03"], branch="task/P15-L03")
            tests = [{"name": "a", "status": "failed", "output": "red"}] + \
                    [{"name": f"g{i}", "status": "passed", "output": ""} for i in range(3)]
            write_results(root, "target/outer/results-linux.json", results(root, tests))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn('books-1  3 of 9 green; "a" waits for P15-L07, P15-L08', out)

    def test_green_check_may_not_go_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("a", by=["P15-L07", "P15-L08"])], outer_cards(),
                              merged=["P15-L07", "P15-L08"], branch="task/P15-T01")
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "failed", "output": "assert"}]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn('"a"', out)
            self.assertIn("books", out)

    def test_early_green_is_pointed_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("a", by=["P15-L08"])], outer_cards(),
                              merged=[], branch="task/P15-L07")
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn('green before its cards: "a" (waits for P15-L08). Is the check too loose?', out)

    def test_registered_check_must_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry(n, by=["P15-L07"]) for n in ("a", "b", "c")]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"], branch="task/P15-L07")
            tests = [
                {"name": "b", "status": "ignored", "output": ""},
                {"name": "c", "status": "passed", "output": "skipped: no docker here\n"},
            ]
            write_results(root, "target/outer/results-linux.json", results(root, tests))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn('no test named "a"', out)
            self.assertIn('"b"', out)
            self.assertIn('"c"', out)
            self.assertIn("skipped", out)

    def test_gate_counts_only_what_was_compiled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git(root, "init", "-b", "main")
            write(root, "docs/tasks/blocks.json",
                  json.dumps(registry([entry("a", by=["P15-R08"])]), ensure_ascii=False))
            write(root, "docs/tasks/p15-1-x.json", json.dumps({"tasks": outer_cards()}, ensure_ascii=False))
            git(root, "add", ".")
            git(root, "commit", "-m", "base")
            git(root, "checkout", "-b", "feature")
            write(root, "docs/tasks/p15-1-x.json", json.dumps({"tasks": outer_cards()}, ensure_ascii=False))
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-L13] work")
            git(root, "checkout", "main")
            write(root, "main.txt", "new main\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-R08] main moved")
            git(root, "checkout", "feature")
            git(root, "merge", "--no-ff", "main", "-m", "[P15-L13] merge main")
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "failed", "output": "red"}]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn('"a" waits for P15-R08', out)
            # single-commit history is refused
            shallow = pathlib.Path(tmp) / "s"
            shallow.mkdir()
            git(shallow, "init", "-b", "main")
            write(shallow, "docs/tasks/blocks.json", json.dumps(registry([entry("b", by=[])])))
            write(shallow, "docs/tasks/p15-1-x.json", json.dumps({"tasks": outer_cards()}))
            git(shallow, "add", ".")
            git(shallow, "commit", "-m", "only")
            write_results(shallow, "target/outer/results-linux.json", results(shallow, {}))
            r = run_outer(shallow, "gate", "--results", str(shallow / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("git history is cut off; set fetch-depth: 0", r.stdout + r.stderr)

    def test_mine_answers_for_one_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("a", by=["P15-L08"]), entry("b", by=["P15-L08"])],
                              outer_cards(), merged=["P15-L08"], branch="task/P15-L08")
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "passed", "output": ""},
                {"name": "b", "status": "failed", "output": "assert"},
            ]))
            r = run_outer(root, "mine", "P15-L08", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('"b"', r.stdout + r.stderr)
            # no results yet
            r = run_outer(root, "mine", "P15-L08", "--results", str(root / "target/outer/missing.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("no results yet: run", r.stdout + r.stderr)
            # previous commit results
            old_commit = git(root, "rev-parse", "HEAD^").stdout.strip()
            write_results(root, "target/outer/results-old.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}], commit=old_commit))
            r = run_outer(root, "mine", "P15-L08", "--results", str(root / "target/outer/results-old.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn(f"these results are for {old_commit[:7]}", r.stdout + r.stderr)
            # no b row
            write_results(root, "target/outer/results-nob.json", results(root, [{"name": "a", "status": "passed", "output": ""}]))
            r = run_outer(root, "mine", "P15-L08", "--results", str(root / "target/outer/results-nob.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('"b" did not run', r.stdout + r.stderr)
        # outer card X33: one body not written, then written
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", card="P15-X33", by=["P15-L07"]),
                  entry("b", card="P15-X33", by=["P15-L99"]),
                  entry("c", card="P15-X33", by=["P15-L98"], late=True)]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-X33"], branch="task/P15-X33")
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "failed", "output": "not built yet: P15-L07"},
                {"name": "b", "status": "failed", "output": "not built yet: P15-L99"},
            ]))
            r = run_outer(root, "mine", "P15-X33", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("c", r.stdout + r.stderr)
            self.assertIn("body", r.stdout + r.stderr)
            # body exists now: all three findings, two wait lines
            write(root, "tests/scenarios/tests/outer_x33.rs", "fn c() {}\n")
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "failed", "output": "not built yet: P15-L07"},
                {"name": "b", "status": "failed", "output": "not built yet: P15-L99"},
                {"name": "c", "status": "failed", "output": "not built yet: P15-L98"},
            ]))
            r = run_outer(root, "mine", "P15-X33", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('"a" waits for P15-L07', r.stdout + r.stderr)
            self.assertIn('"b" waits for P15-L99', r.stdout + r.stderr)

    def test_each_system_judges_its_own_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [
                entry("a", on=["macos"], card="P15-X33", by=["P15-L07"]),
                entry("b", on=["linux", "macos"], card="P15-X33", by=["P15-L07"]),
                entry("c", on=["nightly"], card="P15-X33", by=["P15-L07"]),
                entry("d", card="P15-X33", by=["P15-L07"]),
                entry("e", card="P15-X32", by=["P15-L07"]),
            ]
            cards = outer_cards()
            for c in cards:
                if c["id"] == "P15-X32":
                    c["os"] = ["linux"]
            root = outer_repo(tmp, es, cards, merged=["P15-L07"], branch="task/P15-L07")
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "passed", "output": "skipped\n"},
                {"name": "b", "status": "passed", "output": ""},
                {"name": "d", "status": "passed", "output": ""},
                {"name": "e", "status": "passed", "output": ""},
            ], system="linux"))
            r = run_outer(root, "gate", "--on", "linux", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn('"a" judged on macos', out)
            self.assertIn('"c" judged nightly', out)
            write_results(root, "target/outer/results-macos.json", results(root, [
                {"name": "a", "status": "failed", "output": "assert"},
                {"name": "b", "status": "passed", "output": ""},
                {"name": "d", "status": "passed", "output": ""},
            ], system="macos"))
            r = run_outer(root, "gate", "--on", "macos", "--results", str(root / "target/outer/results-macos.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('"a"', r.stdout + r.stderr)
            write_results(root, "target/outer/results-windows.json", results(root, [
                {"name": "d", "status": "failed", "output": "assert"},
            ], system="windows"))
            r = run_outer(root, "gate", "--on", "windows", "--results", str(root / "target/outer/results-windows.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('"d"', r.stdout + r.stderr)
            r = run_outer(root, "filter", "--on", "macos")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            expr = r.stdout.strip()
            for n in ("a", "b", "d"):
                self.assertIn(n, expr)
            self.assertNotIn("c", expr.replace("macos", ""))
            r = run_outer(root, "filter", "--on", "windows")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("d", r.stdout)
            self.assertNotIn("os_container", r.stdout)

    def test_block_status_is_written_on_main(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = []
            for i in range(9):
                es.append(entry(f"b{i}", block="books", stage="1", card="P15-X33", by=["P15-L07"]))
            for i in range(5):
                es.append(entry(f"g{i}", block="graph", stage="1", card="P15-X33", by=["P15-L07"]))
            es += [entry("p0", block="permit", stage="1", card="P15-X33", by=["P15-L07"]),
                   entry("p1", block="permit", stage="1", card="P15-X33", by=["P15-L07"]),
                   entry("p2", block="permit", stage="1", card="P15-X33", by=["P15-L07"]),
                   entry("p3", block="permit", stage="1", card="P15-X33", by=["P15-B34"])]
            cards = outer_cards() + [mkcard("P15-B34", stage="1"), mkcard("P15-X45", stage="3", kind="outer"),
                                     mkcard("P15-T37", stage="3")]
            root = outer_repo(tmp, es, cards, merged=["P15-L07"], branch=None)
            log = pathlib.Path(tmp) / "gh.log"
            bindir = pathlib.Path(tmp) / "bin"
            bindir.mkdir()
            gh = bindir / "gh"
            gh.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$FAKE_GH_LOG\"\n", encoding="utf-8")
            gh.chmod(0o755)
            env = {"PATH": f"{bindir}:{os.environ.get('PATH', '')}", "FAKE_GH_LOG": str(log),
                   "GITHUB_REPOSITORY": "123oqwe/openagent"}
            tests = [{"name": f"b{i}", "status": "passed" if i < 7 else "failed", "output": ""}
                     for i in range(9)]
            tests += [{"name": f"g{i}", "status": "passed", "output": ""} for i in range(5)]
            tests += [{"name": "p0", "status": "passed", "output": ""},
                      {"name": "p1", "status": "passed", "output": ""},
                      {"name": "p2", "status": "passed", "output": ""}]
            for _sys in ("linux", "macos", "windows"):
                write_results(root, f"target/outer/results/results-{_sys}.json", results(root, tests, system=_sys))
            r = run_outer(root, "report", "--results", str(root / "target/outer/results"),
                          "--sha", head(root), env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            lines = log.read_text(encoding="utf-8").splitlines()
            joined = "\n".join(lines)
            self.assertIn("block/books-1", joined)
            self.assertIn("state=pending", joined)
            self.assertIn("7 of 9", joined)
            self.assertIn("block/graph-1", joined)
            self.assertIn("state=success", joined)
            self.assertIn("5 of 5", joined)
            self.assertIn("block/permit-1", joined)
            self.assertIn("3 of 3, 1 waits for P15-B34", joined)
            # packs-3 falls back to the six bridge checks
            log.write_text("", encoding="utf-8")
            bridge = ["published", "unpublished", "resume_once", "callback", "receipt", "cost"]
            for count, label in ((0, "0 of 6"), (5, "5 of 6"), (6, "6 of 6")):
                tests = [{"name": "b" + "i" * 0 + str(i), "status": "passed", "output": ""} for i in range(9)]
                tests += [{"name": f"g{i}", "status": "passed", "output": ""} for i in range(5)]
                tests += [{"name": f"p{i}", "status": "passed", "output": ""} for i in range(3)]
                tests += [{"name": f"test_bridge_{bridge[i]}", "status": "passed" if i < count else "failed", "output": ""}
                          for i in range(6)]
                for _sys in ("linux", "macos", "windows"):
                    write_results(root, f"target/outer/results/results-{_sys}.json", results(root, tests, system=_sys))
                r = run_outer(root, "report", "--results", str(root / "target/outer/results"),
                              "--sha", head(root), env=env)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                joined = log.read_text(encoding="utf-8")
                self.assertIn("block/packs-3", joined)
                self.assertIn(label, joined)
                self.assertNotIn("0 of 0", joined)
                if count < 6:
                    self.assertIn(f"test_bridge_{bridge[count]}", joined)
            log.write_text("", encoding="utf-8")
            skipped = [{"name": n, "status": "skipped", "output": ""}
                       for n in [f"b{i}" for i in range(9)] + [f"g{i}" for i in range(5)]
                       + [f"p{i}" for i in range(3)] + [f"test_bridge_{n}" for n in bridge]]
            for _sys in ("linux", "macos", "windows"):
                write_results(root, f"target/outer/results/results-{_sys}.json",
                              results(root, skipped, system=_sys))
            r = run_outer(root, "report", "--results", str(root / "target/outer/results"),
                          "--sha", head(root), env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            out = log.read_text(encoding="utf-8")
            self.assertIn("block/books-1", out)
            self.assertIn("state=pending", out)
            self.assertIn("0 of 9", out)

    def test_real_model_checks_never_hold_a_pr(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("find_bank", level="eval", block="find", stage="2A", card="P15-D06",
                        by=["P15-K06", "P15-K07"])]
            cards = [mkcard("P15-K06", stage="2A"), mkcard("P15-K07", stage="2A"),
                     mkcard("P15-D06", stage="2A", kind="outer", after=["P15-K07"], cases=[mkcase("find_bank")])]
            root = outer_repo(tmp, es, cards, merged=["P15-K06"], branch="task/P15-K07")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn("judged at the batch gate: find_bank (real model)", out)
            out2 = outer_mod()["eval_lines"](root, set(["P15-K06", "P15-K07"]))
            self.assertIn("judged at the batch gate: find_bank (real model)", "\n".join(out2))
            g = runpy.run_path(str(GATE))
            self.assertTrue(callable(g.get("outer_eval_lines")))


    def test_proof_history_ignores_fake_branch_merge_title(self):
        def build(tmp, real_main):
            es = [entry("a", card="P15-L09", on=["linux"], by=["P15-L08"])]
            cards = outer_cards() + [mkcard("P15-L09", kind="outer", cases=[mkcase("a", where="outer")])]
            root = outer_repo(tmp, es, cards, merged=[], branch="task/P15-L09")
            write_results(root, "target/tdd/first/junit.json", results(root, {"a": "passed"}))
            if not real_main:
                write(root, "fake.txt", "1\n"); git(root, "add", ".")
                git(root, "commit", "-m", "[P15-L08] 假装合过")
            else:
                git(root, "checkout", "main")
                write(root, "real.txt", "1\n"); git(root, "add", ".")
                git(root, "commit", "-m", "[P15-L08] 真合过")
                git(root, "update-ref", "refs/remotes/origin/main", "main")
            return root
        with tempfile.TemporaryDirectory() as tmp:
            root = build(tmp, False)
            r = run_outer(root, "proof", "--card", "P15-L09", "--first", "target/tdd/first")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            got = json.loads((root / "target/tdd/proof.json").read_text(encoding="utf-8"))
            self.assertFalse(got["cases"]["a"].get("by_all_merged", False), got)
            self.assertNotIn("P15-L09", outer_mod()["history_at"](root, "HEAD"))
        with tempfile.TemporaryDirectory() as tmp:
            root = build(tmp, True)
            r = run_outer(root, "proof", "--card", "P15-L09", "--first", "target/tdd/first")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            got = json.loads((root / "target/tdd/proof.json").read_text(encoding="utf-8"))
            self.assertTrue(got["cases"]["a"].get("by_all_merged", False), got)


class OuterPlanAndWhenCase11To19(unittest.TestCase):
    def test_waiting_on_an_unmerged_card_is_not_due(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", by=["P15-L08"]), entry("b", by=["P15-L08"]),
                  entry("c", by=["P15-L08"]), entry("d", by=["P15-L08"]),
                  entry("e", by=["P15-L08"])]
            cards = outer_cards()
            root = outer_repo(tmp, es, cards, merged=["P15-R05", "P15-L08"], branch="task/P15-L08")
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "failed", "output": "not built yet: P15-R12\nstub P15-R12\n"},
                {"name": "b", "status": "failed", "output": "stub P15-R05\n"},
                {"name": "c", "status": "failed", "output": "assertion failed"},
                {"name": "d", "status": "failed", "output": "not built yet: P15-M20\nstub P15-M20\n"},
                {"name": "e", "status": "failed", "output": "not built yet: P15-X33\nstub P15-X33\n"},
            ]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn('a needs P15-R12 too: add it to its "by" in this PR', out)
            self.assertIn("P15-M20 is in batch 2B", out)
            self.assertIn("the body is not written yet", out)
            # add P15-R12 to a's by in this PR: a waits instead of blocking
            reg = json.loads((root / "docs/tasks/blocks.json").read_text())
            for e in reg["outer"]:
                if e["name"] == "a":
                    e["by"].append("P15-R12")
            (root / "docs/tasks/blocks.json").write_text(json.dumps(reg), encoding="utf-8")
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "failed", "output": "not built yet: P15-R12\nstub P15-R12\n"},
                {"name": "b", "status": "passed", "output": ""},
                {"name": "c", "status": "passed", "output": ""},
                {"name": "d", "status": "passed", "output": ""},
                {"name": "e", "status": "passed", "output": ""},
            ]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn('"a" waits for P15-R12', out)
            # scan names merged stub with file and line
            write(root, "crates/agent-runner/src/db/y.rs",
                  'fn stub_no_value() { stub!("P15-R05"); }\n')
            r = run_outer(root, "scan")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-R05 is merged but its stub is still there", r.stdout + r.stderr)
            self.assertIn("crates/agent-runner/src/db/y.rs:1", r.stdout + r.stderr)

    def test_the_card_that_turns_it_green_waits_for_the_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", card="P15-X33", by=["P15-L07", "P15-L08"], stage="1"),
                  entry("d", card="P15-X35", by=["P15-D26", "P15-R37"], stage="3", block="packs")]
            cards = outer_cards() + [mkcard("P15-D26", stage="1"), mkcard("P15-R37", stage="1"),
                                     mkcard("P15-X35", stage="3", kind="outer")]
            root = outer_repo(tmp, es, cards, merged=[], branch=None)
            # initial: X33 and L07 are listed, L08 waits
            r = run_plan(root, "next", "--from-git")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertTrue(any("P15-X33" in l for l in out.splitlines()), out)
            self.assertTrue(any("P15-L07" in l for l in out.splitlines()), out)
            self.assertIn("P15-L08 waits for P15-X33", out)
            # after L07 merged, L08 still waits for X33
            write(root, "m1.txt", "1\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-L07] merged")
            git(root, "update-ref", "refs/remotes/origin/main", "main")
            r = run_plan(root, "next", "--from-git")
            out = r.stdout + r.stderr
            self.assertIn("P15-L08 waits for P15-X33", out)
            # after X33 merged, L08 can be listed
            write(root, "m2.txt", "2\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-X33] merged")
            git(root, "update-ref", "refs/remotes/origin/main", "main")
            r = run_plan(root, "next", "--from-git")
            out = r.stdout + r.stderr
            self.assertTrue(any(l.strip() == "P15-L08" for l in out.splitlines()), out)
            # D26 and R37 do not wait for d's body (different batch)
            self.assertNotIn("P15-D26 waits for P15-X35", out)
            self.assertNotIn("P15-R37 waits for P15-X35", out)

    def test_the_body_in_its_own_by_does_not_wait(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("installed_candidate_is_the_recorded_one", card="P15-D40",
                        by=["P15-S29", "P15-S07", "P15-D40"], stage="1", block="packs")]
            cards = [mkcard("P15-D40", stage="1", kind="outer"), mkcard("P15-S29", stage="1"),
                     mkcard("P15-S07", stage="1")]
            root = outer_repo(tmp, es, cards, merged=["P15-S29", "P15-S07"], branch="task/P15-D40")
            r = run_plan(root, "next", "--from-git")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertTrue(any(l.strip() == "P15-D40" for l in out.splitlines()), out)
            self.assertNotIn("P15-D40 waits for", out)
            # on D40's PR the check is due; red blocks; green needs a break record
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "installed_candidate_is_the_recorded_one",
                                          "status": "failed", "output": "assert"}]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-D40", r.stdout + r.stderr)

    def test_blocks_may_not_wait_on_each_other(self):
        def base(tmp, files, reg):
            root = pathlib.Path(tmp)
            write(root, "docs/tasks/frozen.json", json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}))
            write(root, "docs/tasks/phase0.json", json.dumps({"tasks": [{
                "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L", "owns": [],
                "creates": ["**", "tools/plan.py"], "tests": [], "read": [], "needs_real": [], "cases": [],
                "red_cmd": "true", "green_cmd": "true"}]}))
            for name, cards in files.items():
                write(root, f"docs/tasks/{name}", json.dumps({"tasks": cards}, ensure_ascii=False))
            write(root, "docs/tasks/blocks.json", json.dumps(reg, ensure_ascii=False))
            return root

        def run_bad(cards, reg_builder, needle):
            with tempfile.TemporaryDirectory() as tmp:
                reg = reg_builder(cards)
                root = base(tmp, {"p15-1-x.json": cards}, reg)
                r = run_plan(root, "check")
                out = r.stdout + r.stderr
                self.assertEqual(r.returncode, 1, out)
                for n in (needle if isinstance(needle, list) else [needle]):
                    self.assertIn(n, out)

        # ① card cycle
        cards = [mkcard("P15-L07", after=["P15-R05"]), mkcard("P15-R05", after=["P15-V01"]),
                 mkcard("P15-V01", after=["P15-L07"])]
        run_bad(cards, lambda cs: registry([], blocks=[{"id": "b", "name": "b", "line": "x", "floor": "底", "does": "", "gives": "", "takes": "", "cards": [c["id"] for c in cs]}],
                                           pieces=[{"id": "b-1", "block": "b", "stage": "1", "cards": [c["id"] for c in cs], "needs": []}],
                                           no_block=[]), "P15-R05")
        # ② card in two blocks
        cards = [mkcard("P15-L07")]
        run_bad(cards, lambda cs: registry([], blocks=[
            {"id": "b1", "name": "b", "line": "x", "floor": "底", "does": "", "gives": "", "takes": "", "cards": ["P15-L07"]},
            {"id": "b2", "name": "b", "line": "x", "floor": "底", "does": "", "gives": "", "takes": "", "cards": ["P15-L07"]}],
            pieces=[{"id": "b1-1", "block": "b1", "stage": "1", "cards": ["P15-L07"], "needs": []}]), ["P15-L07", "b1", "b2"])
        # ③ card in no block and not no_block
        cards = [mkcard("P15-L07")]
        run_bad(cards, lambda cs: registry([], blocks=[], pieces=[], no_block=[]), "P15-L07")
        # ④ batch 1 lower floor needs upper floor
        cards = [mkcard("P15-L07"), mkcard("P15-L08")]
        run_bad(cards, lambda cs: registry([], blocks=[
            {"id": "lower", "name": "l", "line": "x", "floor": "底", "does": "", "gives": "", "takes": "", "cards": ["P15-L07"]},
            {"id": "upper", "name": "u", "line": "x", "floor": "上", "does": "", "gives": "", "takes": "", "cards": ["P15-L08"]}],
            pieces=[{"id": "lower-1", "block": "lower", "stage": "1", "cards": ["P15-L07"], "needs": ["upper-1"]},
                    {"id": "upper-1", "block": "upper", "stage": "1", "cards": ["P15-L08"], "needs": []}]),
            ["lower", "upper"])
        # ⑤ different batch allowed
        with tempfile.TemporaryDirectory() as tmp:
            cards = [mkcard("P15-L07", stage="2A"), mkcard("P15-L08", stage="2B")]
            reg = registry([], blocks=[
                {"id": "lower", "name": "l", "line": "x", "floor": "中", "does": "", "gives": "", "takes": "", "cards": ["P15-L08"]},
                {"id": "upper", "name": "u", "line": "x", "floor": "上", "does": "", "gives": "", "takes": "", "cards": ["P15-L07"]}],
                pieces=[{"id": "lower-2b", "block": "lower", "stage": "2B", "cards": ["P15-L08"], "needs": ["upper-2a"]},
                        {"id": "upper-2a", "block": "upper", "stage": "2A", "cards": ["P15-L07"], "needs": []}],
                no_block=[])
            root = base(tmp, {"p15-2a-x.json": [cards[0]], "p15-2b-x.json": [cards[1]]}, reg)
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # ⑥ G05 in no_block and P1 card not checked
        with tempfile.TemporaryDirectory() as tmp:
            cards = [mkcard("P15-G05", stage="2A")]
            reg = registry([], blocks=[], pieces=[], no_block=["P15-G05"])
            root = base(tmp, {"p15-2a-x.json": cards}, reg)
            write(root, "docs/tasks/cross.json", json.dumps({"tasks": [{"id": "P1-K05", "title": "x", "phase": 1, "tier": "strong", "size": "S", "owns": [], "tests": [], "read": [], "needs_real": [], "cases": [], "red_cmd": "true", "green_cmd": "true"}]}))
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # ⑦ by has optional card
        cards = [mkcard("P15-C19", optional=True)]
        run_bad(cards, lambda cs: registry([entry("a", by=["P15-C19"])], blocks=[{"id": "b", "name": "b", "line": "x", "floor": "底", "does": "", "gives": "", "takes": "", "cards": []}],
                                           pieces=[], no_block=["P15-C19"]), "P15-C19")
        # ⑧ unknown card in by
        run_bad([], lambda cs: registry([entry("a", by=["P15-Z99"])], blocks=[], pieces=[], no_block=[]), "P15-Z99")
        # ⑨ check in batch 3 by all batch 1
        cards = [mkcard("P15-L07", stage="1")]
        run_bad(cards, lambda cs: registry([entry("a", stage="3", by=["P15-L07"])], blocks=[], pieces=[], no_block=["P15-L07"]),
                ['every "by" card is in an earlier batch: move the check, or name the card that finishes it', "a"])
        # ⑩ same layer blocks need each other allowed
        with tempfile.TemporaryDirectory() as tmp:
            cards = [mkcard("P15-L07"), mkcard("P15-L08")]
            reg = registry([], blocks=[
                {"id": "b1", "name": "b", "line": "x", "floor": "底", "does": "", "gives": "", "takes": "", "cards": ["P15-L07"]},
                {"id": "b2", "name": "b", "line": "x", "floor": "底", "does": "", "gives": "", "takes": "", "cards": ["P15-L08"]}],
                pieces=[{"id": "b1-1", "block": "b1", "stage": "1", "cards": ["P15-L07"], "needs": ["b2-1"]},
                        {"id": "b2-1", "block": "b2", "stage": "1", "cards": ["P15-L08"], "needs": ["b1-1"]}], no_block=[])
            root = base(tmp, {"p15-1-x.json": cards}, reg)
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_outer_checks_must_be_red_when_registered(self):
        om = outer_mod()
        classify = om.get("classify_red")
        self.assertTrue(callable(classify), "outer.py needs classify_red")
        commit = "a" * 40
        tests = {
            "ok_assert": {"name": "a", "status": "failed", "assertion": True, "output": "assertion failed"},
            "compile": {"name": "a", "status": "failed", "assertion": False, "output": "could not compile"},
            "ignored": {"name": "a", "status": "ignored", "assertion": False, "output": ""},
            "not_collected": None,
            "empty": {"name": "other", "status": "passed", "assertion": False, "output": ""},
            "wrong_commit": {"name": "a", "status": "failed", "assertion": True, "output": "assert", "commit": "b" * 40},
        }
        self.assertEqual(classify(tests["ok_assert"], "a", commit, commit)["state"], "red")
        for k in ("compile", "ignored", "not_collected", "empty", "wrong_commit"):
            res = classify(tests[k], "a", commit, commit)
            self.assertNotEqual(res["state"], "red", k)
            self.assertTrue(res["reason"], k)
        # source status: built yet refs
        reg = [entry("a", card="P15-X32", by=["P15-L07"]),
               entry("b", card="P15-X32", by=["P15-L07"]),
               entry("c", card="P15-X32", by=["P15-L07"]),
               entry("d", card="P15-X32", by=["P15-L07"]),
               entry("e", card="P15-X32", by=["P15-L08"]),
               entry("f", card="P15-X32", by=["P15-L07", "P15-L08"])]
        cards = outer_cards() + [mkcard("P15-A01", stage="1")]
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, reg, cards, merged=["P15-L07"], branch="task/P15-L07")
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "failed", "output": "not built yet: P15-L07"},
                {"name": "b", "status": "failed", "output": "assertion failed"},
                {"name": "c", "status": "failed", "output": "not built yet: P15-A01"},
                {"name": "d", "status": "failed", "output": "not built yet: P15-X32"},
                {"name": "e", "status": "passed", "output": ""},
                {"name": "f", "status": "passed", "output": ""},
            ]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("the body is not written yet", out)
            self.assertIn("too loose", out)

    def test_card_text_lists_what_it_turns_green(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write(root, "docs/tasks/frozen.json", json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}))
            write(root, "docs/tasks/phase0.json", json.dumps({"tasks": [{
                "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L", "owns": [],
                "creates": ["**"], "tests": [], "read": [], "needs_real": [], "cases": [],
                "red_cmd": "true", "green_cmd": "true"}]}))
            cards = [mkcard("P15-L08", stage="1"), mkcard("P15-L09", stage="1"),
                     mkcard("P15-X33", stage="1", kind="outer")]
            write(root, "docs/tasks/p15-1-x.json", json.dumps({"tasks": cards}))
            reg = registry([
                entry("first_check", card="P15-X33", by=["P15-L08"]),
                entry("second_check", card="P15-X33", by=["P15-L08", "P15-L09"]),
            ], blocks=[], pieces=[], no_block=["P15-L08", "P15-L09", "P15-X33"])
            write(root, "docs/tasks/blocks.json", json.dumps(reg))
            r = run_plan(root, "card", "P15-L08")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn("turns_green", out)
            self.assertIn("first_check", out)
            self.assertIn("second_check", out)
            self.assertIn("P15-L09", out)

    def test_later_batch_does_not_wait_for_a_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write(root, "docs/tasks/frozen.json", json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}))
            write(root, "docs/tasks/phase0.json", json.dumps({"tasks": [{
                "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L", "owns": [],
                "creates": ["**"], "tests": [], "read": [], "needs_real": [], "cases": [],
                "red_cmd": "true", "green_cmd": "true"}]}))
            a = mkcard("P15-L07", stage="1", edits=["crates/a/x.rs"])
            b = mkcard("P15-L08", stage="2A", edits=["crates/a/x.rs"])
            g1 = mkcard("P15-G01", stage="1")
            g2 = mkcard("P15-G05", stage="2A")
            x6 = mkcard("P15-X06", stage="1", kind="gate", cases=[mkcase("z")])
            write(root, "docs/tasks/p15-1-x.json", json.dumps({"tasks": [a, b, g1]}))
            write(root, "docs/tasks/p15-2a-x.json", json.dumps({"tasks": [g2, x6]}))
            write(root, "docs/tasks/blocks.json", json.dumps(registry([entry("z", card="P15-X06", by=["P15-G01"], then="确定的结果")], blocks=[], pieces=[], no_block=[c["id"] for c in (a, b, g1, g2, x6)])))
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = run_plan(root, "next", "--merged", "P15-G01")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn("P15-L07", out)
            self.assertNotIn("P15-L08 waits for P15-L07", out)
            self.assertNotIn("P15-L08", [l.strip() for l in out.splitlines() if " waits for " not in l])
            import runpy
            pl = runpy.run_path(str(PLAN))
            deps = pl["p15_deps"]({c["id"]: c for c in (a, b, g1, g2, x6)})
            self.assertNotIn("P15-L07", deps["P15-L08"])
            self.assertIn("P15-X06", pl["closure"](deps, "P15-L08"))

    def test_next_version_waits_for_the_last_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            binp = root / "bin"
            binp.mkdir(exist_ok=True)
            fake = binp / "gh"
            fake.write_text("#!/bin/sh\nprintf '[{\"status\":\"completed\",\"conclusion\":\"success\"}]\\n'\n", encoding="utf-8")
            fake.chmod(0o755)
            genv = {**os.environ, "PATH": str(binp) + os.pathsep + os.environ.get("PATH", ""),
                    "GITHUB_REPOSITORY": "123oqwe/openagent"}
            git(root, "init", "-b", "main")
            write(root, "docs/tasks/frozen.json", json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}))
            write(root, "docs/tasks/phase0.json", json.dumps({"tasks": [{
                "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L", "owns": [],
                "creates": ["**"], "tests": [], "read": [], "needs_real": [], "cases": [],
                "red_cmd": "true", "green_cmd": "true"}]}))
            g1 = mkcard("P15-G01", stage="1")
            x6 = mkcard("P15-X06", stage="1", kind="gate")
            g5 = mkcard("P15-G05", stage="2A")
            g6 = mkcard("P15-G06", stage="2B", after=["P15-G05"])
            write(root, "docs/tasks/p15-1-x.json", json.dumps({"tasks": [g1, x6]}))
            write(root, "docs/tasks/p15-2a-x.json", json.dumps({"tasks": [g5]}))
            write(root, "docs/tasks/p15-2b-x.json", json.dumps({"tasks": [g6]}))
            write(root, "docs/tasks/blocks.json", json.dumps(registry([], blocks=[], pieces=[], no_block=[c["id"] for c in (g1, x6, g5, g6)])))
            git(root, "add", ".")
            git(root, "commit", "-m", "base")
            write(root, "docs/gates/1.md", "Result: pass\nCommit: " + "a" * 40 + "\n")
            # X06 not merged: G05 not listed
            r = run_plan(root, "next", "--merged", "P15-G01", env=genv)
            selected = [l.strip() for l in r.stdout.splitlines() if l.strip() and " waits for " not in l]
            self.assertNotIn("P15-G05", selected)
            # X06 merged but main red (no acceptance file): not listed
            write(root, "docs/gates/1.md", "Result: fail\nCommit: " + "a" * 40 + "\n")
            write(root, "m.txt", "1\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-X06] gate")
            git(root, "update-ref", "refs/remotes/origin/main", "main")
            r = run_plan(root, "next", "--from-git", env=genv)
            selected = [l.strip() for l in r.stdout.splitlines() if l.strip() and " waits for " not in l]
            self.assertNotIn("P15-G05", selected)
            # acceptance for wrong commit: not listed
            write(root, "docs/gates/1.md", "Result: pass\nCommit: " + "b" * 40 + "\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "wrong acceptance")
            git(root, "update-ref", "refs/remotes/origin/main", "main")
            r = run_plan(root, "next", "--from-git", env=genv)
            selected = [l.strip() for l in r.stdout.splitlines() if l.strip() and " waits for " not in l]
            self.assertNotIn("P15-G05", selected)
            # complete pass: G05 listed
            write(root, "docs/gates/1.md", "Result: pass\nCommit: " + head(root) + "\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "complete acceptance")
            git(root, "update-ref", "refs/remotes/origin/main", "main")
            r = run_plan(root, "next", "--from-git", env=genv)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            selected = [l.strip() for l in out.splitlines() if l.strip() and " waits for " not in l]
            self.assertIn("P15-G05", selected)
            # G06 still waits for G05, not 2A's last gate
            self.assertNotIn("P15-G06", selected)
            write(root, "m2.txt", "2\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-G05] skeleton")
            git(root, "update-ref", "refs/remotes/origin/main", "main")
            r = run_plan(root, "next", "--from-git", env=genv)
            out = r.stdout + r.stderr
            self.assertIn("P15-G06", out)

    def test_next_requires_merged_parents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write(root, "docs/tasks/frozen.json", json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}))
            write(root, "docs/tasks/phase0.json", json.dumps({"tasks": [{
                "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L", "owns": [],
                "creates": ["**"], "tests": [], "read": [], "needs_real": [], "cases": [],
                "red_cmd": "true", "green_cmd": "true"}]}))
            g = mkcard("P15-G01", stage="1")
            a = mkcard("P15-L07", stage="1", after=["P15-G01"])
            b = mkcard("P15-L08", stage="1", after=["P15-G01"])
            c = mkcard("P15-L09", stage="1", after=["P15-G01", "P15-L10"])
            d = mkcard("P15-L10", stage="1", after=["P15-G01"])
            dep = mkcard("P15-L11", stage="1", after=["P15-L07"])
            write(root, "docs/tasks/p15-1-x.json", json.dumps({"tasks": [g, a, b, c, d, dep]}))
            write(root, "docs/tasks/blocks.json", json.dumps(registry([], blocks=[], pieces=[], no_block=[x["id"] for x in (g, a, b, c, d, dep)])))
            for order in (["P15-G01"], ["P15-G01"]):
                r = run_plan(root, "next", "--merged", ",".join(order))
                lines = [l.strip() for l in r.stdout.splitlines() if l.strip()]
                self.assertIn("P15-L07", lines)
                self.assertIn("P15-L08", lines)
                self.assertNotIn("P15-L09", lines)
                self.assertLess(lines.index("P15-L07"), lines.index("P15-L08"))

    def test_red_requires_assertion(self):
        om = outer_mod()
        classify = om.get("classify_red")
        self.assertTrue(callable(classify))
        commit = "c" * 40
        good = {"name": "outer_case", "status": "failed", "assertion": True, "output": "assertion failed"}
        self.assertEqual(classify(good, "outer_case", commit, commit)["state"], "red")
        cases = [
            ("compile failure", {"name": "outer_case", "status": "failed", "assertion": False, "output": "error[E0001]"}),
            ("ignored", {"name": "outer_case", "status": "ignored", "assertion": False, "output": ""}),
            ("not collected", None),
            ("empty result", {"name": "other", "status": "passed", "assertion": False, "output": ""}),
            ("wrong commit", {"name": "outer_case", "status": "failed", "assertion": True, "output": "assert", "commit": "d" * 40}),
            ("skipped line", {"name": "outer_case", "status": "passed", "assertion": False, "output": "skipped: no docker here"}),
        ]
        for label, res in cases:
            got = classify(res, "outer_case", commit, commit)
            self.assertNotEqual(got["state"], "red", label)
            self.assertTrue(got["reason"], label)


class OuterCrossCases20To30(unittest.TestCase):
    def scan_repo(self, tmp, source_files, entries=None, cards=None, merged=(), tables=None, areas=None, branch=None):
        root = pathlib.Path(tmp) / "r"
        files = {
            "docs/tasks/blocks.json": json.dumps(registry(entries or [], cards=cards) if False else registry(entries or [], tables=tables, areas=areas), ensure_ascii=False),
            "docs/tasks/p15-1-x.json": json.dumps({"tasks": cards or outer_cards()}, ensure_ascii=False),
        }
        files.update(source_files)
        init_repo(root, files, merged=merged, branch=branch)
        return root

    def test_own_tests_do_not_count_as_a_crossing(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = {
                "crates/agent-runner/src/db/end.rs": "fn x() { budget::close(1); }\n",
                "crates/agent-runner/src/budget/close.rs":
                    'pub fn close(n: i32) {\n    mark!("budget::close");\n    let _ = n;\n}\n',
            }
            cards = outer_cards() + [mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/end.rs"]),
                                     mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/close.rs"])]
            root = self.scan_repo(tmp, src, entries=[entry("a", card="P15-X07", by=["P15-R01", "P15-L03"])],
                                  cards=cards, merged=["P15-R01", "P15-L03", "P15-X07"])
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}]))
            seam_file(root, "a", ["fn budget::close real crates/agent-runner/src/budget/close.rs:2"] * 30)
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"),
                          "--seam-log", str(root / "target/seam"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("no green outer test crosses runner/db -> budget::close with both sides real", out)
            seam_file(root, "a", ["fn budget::close real crates/agent-runner/src/budget/close.rs:2",
                                  "fn budget::close real crates/agent-runner/src/db/end.rs:1"])
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"),
                          "--seam-log", str(root / "target/seam"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_one_fake_voids_the_crossing(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = {
                "crates/agent-runner/src/db/end.rs":
                    "fn x() { budget::close(1); wait::arrive(); guard::lookup(); }\n",
                "crates/agent-runner/src/budget/close.rs":
                    'pub fn close() { mark!("budget::close"); }\npub fn arrive() { mark!("wait::arrive"); }\n',
                "crates/agent-runner/src/approve/look.rs":
                    'pub fn lookup() { mark!("guard::lookup"); }\n',
            }
            cards = outer_cards() + [mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/end.rs"]),
                                     mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/close.rs"]),
                                     mkcard("P15-L04", stage="1", owns=["crates/agent-runner/src/approve/look.rs"])]
            root = self.scan_repo(tmp, src, entries=[entry("a", card="P15-X07", by=["P15-R01", "P15-L03"]),
                                                     entry("b", card="P15-X07", by=["P15-R01", "P15-L04"])],
                                  cards=cards, merged=["P15-R01", "P15-L03", "P15-L04", "P15-X07"])
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "passed", "output": ""},
                {"name": "b", "status": "passed", "output": ""},
            ]))
            seam_file(root, "a", [
                "fn budget::close real crates/agent-runner/src/db/end.rs:1",
                "fn wait::arrive real crates/agent-runner/src/db/end.rs:1",
                "fn guard::lookup real crates/agent-runner/src/db/end.rs:1",
                "fn wait::arrive fake",
            ])
            seam_file(root, "b", [
                "fn guard::lookup real crates/agent-runner/src/db/end.rs:1",
                "fn model::ask fake",
                "fn world::write fake",
                "fn clock::now fake",
                "fn os_service::read_dir fake",
                "fn guard::lookup fake",
            ])
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"),
                          "--seam-log", str(root / "target/seam"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("wait::arrive", out)
            self.assertNotIn("guards::lookup", out)

    def test_a_cut_that_never_happened_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("a", card="P15-X07", by=["P15-L07"])], outer_cards(),
                              merged=["P15-L07", "P15-X07"], branch=None)
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}]))
            seam_file(root, "a", ["want db.commit.after@run/wait_closed:1"])
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"),
                          "--seam-log", str(root / "target/seam"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn('the cut in "a" was never reached', out)
            seam_file(root, "a", ["want db.commit.after@run/wait_closed:1",
                                  "cut db.commit.after@run/wait_closed:1"])
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"),
                          "--seam-log", str(root / "target/seam"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_call_nobody_crossed_holds_the_gate(self):
        # ① and ② approve::later called from verify/frame.rs, nobody crossed
        with tempfile.TemporaryDirectory() as tmp:
            src = {
                "crates/agent-runner/src/verify/frame.rs": "fn x() { approve::later(); }\n",
                "crates/agent-runner/src/approve/later.rs":
                    'pub fn later() { mark!("approve::later"); }\n',
            }
            cards = outer_cards() + [mkcard("P15-V01", stage="1", owns=["crates/agent-runner/src/verify/frame.rs"]),
                                     mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/approve/later.rs"]),
                                     mkcard("P15-X06", stage="1", kind="gate"),
                                     mkcard("P15-L09", stage="1")]
            root = self.scan_repo(tmp, src, entries=[entry("a", card="P15-X07", by=["P15-V01", "P15-L03"])],
                                  cards=cards, merged=["P15-V01", "P15-L03", "P15-X07"], branch="task/P15-L09")
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}]))
            # ordinary card not last: summary only
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"),
                          "--seam-log", str(root / "target/seam"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("not crossed yet: verify/frame -> approve::later", r.stdout + r.stderr)
            # gate card P15-X06 is strict
            git(root, "checkout", "-b", "task/P15-X06")
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"),
                          "--seam-log", str(root / "target/seam"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("not crossed yet: verify/frame -> approve::later", r.stdout + r.stderr)
        # ③ marked budget::raises only called in tests
        with tempfile.TemporaryDirectory() as tmp:
            src = {
                "crates/agent-runner/src/budget/raises.rs": 'pub fn raises() { mark!("budget::raises"); }\n',
                "crates/agent-runner/src/budget/other.rs": "fn y() { let _ = raises; }\n",
            }
            cards = outer_cards() + [mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/raises.rs"]),
                                     mkcard("P15-X06", stage="1", kind="gate"),
                                     mkcard("P15-L09", stage="1")]
            root = self.scan_repo(tmp, src, entries=[], cards=cards, merged=["P15-L03"], branch="task/P15-L09")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("budget::raises", r.stdout + r.stderr)
            git(root, "checkout", "-b", "task/P15-X06")
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("nobody calls yet: budget::raises", r.stdout + r.stderr)
            git(root, "checkout", "-B", "task/P15-L09")
            # all other cards merged -> last card strict
            write_results(root, "target/outer/results-linux.json", results(root, []))
            for c in cards:
                if c["id"] != "P15-L09":
                    write(root, f"m-{c['id']}.txt", "m\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "merged rest", "--allow-empty")
            # avoid fake merged cards: set --merged explicit
            r = run_outer(root, "gate", "--merged", ",".join(c["id"] for c in cards if c["id"] != "P15-L09"),
                          "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("nobody calls budget::raises", out)
        # ④ three marked, all called (parts.rs table not a call; own file call counts; method call counts)
        with tempfile.TemporaryDirectory() as tmp:
            src = {
                "crates/agent-runner/src/budget/reconcile.rs": 'pub fn reconcile() { mark!("budget::reconcile"); }\n',
                "crates/agent-runner/src/parts.rs": 'let t = [("reconcile", budget::reconcile)];\n',
                "crates/agent-runner/src/route/plan.rs": 'pub fn plan_of() { mark!("plan_of"); }\nfn caller() { plan_of(); }\n',
                "crates/agent-std/src/env/probe.rs": 'impl EnvProbe { pub fn refresh(&self) { mark!("EnvProbe::refresh"); } }\nfn caller(envs: EnvProbe) { envs.refresh(); }\n',
            }
            cards = outer_cards() + [mkcard("P15-L03", stage="1"), mkcard("P15-L09", stage="1")]
            root = self.scan_repo(tmp, src, entries=[], cards=cards, merged=[], branch="task/P15-L09")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            others = ",".join(c["id"] for c in cards if c["id"] != "P15-L09")
            r = run_outer(root, "gate", "--merged", others, "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # ⑤ save::take not called anywhere, only child.stdout.take()
        with tempfile.TemporaryDirectory() as tmp:
            src = {
                "crates/agent-runner/src/budget/save.rs": 'pub fn take() { mark!("save::take"); }\n',
                "crates/agent-runner/src/drive/x.rs": "fn y(child: Child) { child.stdout.take(); }\n",
            }
            cards = outer_cards() + [mkcard("P15-L03", stage="1"), mkcard("P15-L09", stage="1")]
            root = self.scan_repo(tmp, src, entries=[], cards=cards, merged=[], branch="task/P15-L09")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            others = ",".join(c["id"] for c in cards if c["id"] != "P15-L09")
            r = run_outer(root, "gate", "--merged", others, "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("nobody calls save::take", out)
        # ⑥ only comment, hint string, cfg(test)
        with tempfile.TemporaryDirectory() as tmp:
            src = {
                "crates/agent-runner/src/budget/raises.rs":
                    'pub fn raises() { mark!("budget::raises"); }\n'
                    "// budget::raises is mentioned here\n"
                    'const HINT: &str = "budget::raises";\n'
                    "#[cfg(test)]\nmod tests { fn t() { budget::raises(); } }\n",
            }
            cards = outer_cards() + [mkcard("P15-L03", stage="1"), mkcard("P15-L09", stage="1")]
            root = self.scan_repo(tmp, src, entries=[], cards=cards, merged=[], branch="task/P15-L09")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            others = ",".join(c["id"] for c in cards if c["id"] != "P15-L09")
            r = run_outer(root, "gate", "--merged", others, "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("nobody calls budget::raises", out)

    def test_stubs_are_written_one_way(self):
        def scan(src, cards, merged=()):
            with tempfile.TemporaryDirectory() as tmp:
                root = self.scan_repo(tmp, src, entries=[], cards=cards, merged=merged)
                return root, run_outer(root, "scan")
        cards = outer_cards() + [mkcard("P15-G01", stage="1", owns=["crates/agent-std/src/env/a.rs"]),
                                 mkcard("P15-R05", stage="1", owns=["crates/agent-runner/src/db/y.rs"])]
        src_ok = {
            "crates/agent-std/src/env/a.rs":
                'pub fn f() { stub!("P15-G01"); }\npub fn g() { let x = 1; if x > 0 { panic!("real bug"); } }\n',
        }
        _, r = scan(src_ok, cards)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ok stubs_say_not_yet", r.stdout + r.stderr)
        bads = [
            ("todo", {"crates/agent-std/src/env/a.rs": "pub fn f() {\n    todo!()\n}\n"}, "todo!"),
            ("unknown", {"crates/agent-std/src/env/a.rs": 'pub fn f() { stub!("P15-Z99"); }\n'}, "P15-Z99"),
            ("not owned", {"crates/agent-runner/src/db/y.rs": 'pub fn f() { stub!("P15-G01"); }\n'}, "crates/agent-runner/src/db/y.rs"),
            ("merged", {"crates/agent-runner/src/db/y.rs": 'pub fn f() { stub!("P15-R05"); }\n'}, "P15-R05 is merged but its stub is still there"),
            ("empty script", {"tools/empty.sh": "#!/bin/sh\nexit 0\n"}, "tools/empty.sh"),
        ]
        for label, src, needle in bads:
            with self.subTest(label=label):
                _, r = scan(src, cards, merged=["P15-R05"])
                out = r.stdout + r.stderr
                self.assertEqual(r.returncode, 1, out)
                self.assertIn(needle, out)
                self.assertIn(".rs:1" if needle != "tools/empty.sh" else "tools/empty.sh", out)

    def test_sql_on_somebody_elses_table_is_red(self):
        cards = outer_cards() + [mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/z.rs",
                                                                     "crates/agent-runner/src/task/scrub.rs",
                                                                     "crates/agent-runner/src/task/create.rs"]),
                                 mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/b.rs"])]
        def case(src):
            with tempfile.TemporaryDirectory() as tmp:
                root = self.scan_repo(tmp, src, entries=[], cards=cards)
                return run_outer(root, "scan")
        r = case({"crates/agent-runner/src/db/z.rs": "fn f() { sql(\"UPDATE asks SET x=1\"); }\n"})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("asks belongs to ledger; call its function", r.stdout + r.stderr)
        self.assertIn("crates/agent-runner/src/db/z.rs:1", r.stdout + r.stderr)
        r = case({"crates/agent-runner/src/db/z.rs": "fn f() { sql(\"SELECT * FROM asks\"); }\n"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = case({"crates/agent-runner/src/budget/b.rs": "fn f() { sql(\"UPDATE asks SET x=1\"); }\n"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = case({"crates/agent-runner/src/task/scrub.rs": "fn f() { sql(\"UPDATE asks SET x=1\"); }\n"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = case({"crates/agent-runner/src/task/create.rs": "fn f() { sql(\"UPDATE asks SET x=1\"); }\n"})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("asks belongs to ledger; call its function", r.stdout + r.stderr)

    def test_skeleton_requires_one_complete_pr(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git(root, "init", "-b", "main")
            write(root, "docs/tasks/blocks.json", json.dumps(registry([entry("a", card="P15-X07", by=["P15-G05"])])))
            write(root, "docs/tasks/p15-2a-x.json", json.dumps({"tasks": [mkcard("P15-G05", stage="2A"), mkcard("P15-L09", stage="2A", after=["P15-G05"])]}))
            git(root, "add", ".")
            git(root, "commit", "-m", "base")
            write(root, "a.txt", "a\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-G05a] partial")
            write(root, "b.txt", "b\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-G05b] partial two")
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "failed", "output": "assert"}]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn('"a" waits for P15-G05', out)
            write(root, "c.txt", "c\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-G05] complete skeleton")
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "failed", "output": "assert"}]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn('"a" is red again in block books (books-1)', out)

    def test_moving_code_inside_a_module_asks_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = {"crates/agent-runner/src/db/new_file.rs": "pub fn moved() { let x = 1; }\n"}
            root = self.scan_repo(tmp, src, entries=[], cards=outer_cards())
            r = run_outer(root, "scan")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            write_results(root, "target/outer/results-linux.json", results(root, []))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("registry", (r.stdout + r.stderr).lower())

    def test_names_that_come_with_their_bodies(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", card="P15-X33", by=["P15-L07", "P15-L08"], late=True)]
            cards = outer_cards()
            root = outer_repo(tmp, es, cards, merged=[], branch="task/P15-L07")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn('"a" comes with P15-X33', out)
            # a branch commit title is not a main merge
            write(root, "m.txt", "m\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-X33] outer")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn('"a" comes with P15-X33', out)
            self.assertNotIn("P15-X33 is merged", out)
        # author merged on main, no test
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", card="P15-X33", by=["P15-L07", "P15-L08"], late=True)]
            cards = outer_cards()
            root = outer_repo(tmp, es, cards, merged=["P15-X33"], branch="task/P15-L07")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn('P15-X33 is merged but there is no test named "a"', out)
            # author merged, test exists, by still waiting
            write(root, "tests/scenarios/tests/outer_x33.rs", "fn a() {}\n")
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn("waits for", out)
        # plan.py check --scope compares given/when/then and requires registration
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write(root, "docs/tasks/frozen.json", json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}))
            write(root, "docs/tasks/phase0.json", json.dumps({"tasks": [{
                "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L", "owns": [],
                "creates": ["**"], "tests": [], "read": [], "needs_real": [], "cases": [],
                "red_cmd": "true", "green_cmd": "true"}]}))
            case = mkcase("a", given="〔接缝，真的：ledger〕the same words", when="w", then="t")
            x33 = mkcard("P15-X33", stage="1", kind="outer", cases=[case])
            l07 = mkcard("P15-L07", stage="1")
            write(root, "docs/tasks/p15-1-x.json", json.dumps({"tasks": [x33, l07]}))
            reg = registry([entry("a", card="P15-X33", by=["P15-L07"], given="the same words", when="w", then="t")],
                           blocks=[], pieces=[], no_block=["P15-X33", "P15-L07"])
            write(root, "docs/tasks/blocks.json", json.dumps(reg))
            r = run_plan(root, "check", "--scope")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            reg["outer"][0]["then"] = "t 2"
            write(root, "docs/tasks/blocks.json", json.dumps(reg))
            r = run_plan(root, "check", "--scope")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("a", out)
            # missing registration
            reg["outer"] = [{**reg["outer"][0], "name": "b"}]
            write(root, "docs/tasks/blocks.json", json.dumps(reg))
            r = run_plan(root, "check", "--scope")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("a", out)

    def test_missing_by_is_added_by_somebody_else(self):
        def setup(tmp, actor=None, include_stub=True):
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git(root, "init", "-b", "main")
            write(root, "docs/tasks/frozen.json", json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}))
            write(root, "docs/tasks/phase0.json", json.dumps({"tasks": [{
                "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L", "owns": [],
                "creates": ["**"], "tests": [], "read": [], "needs_real": [], "cases": [],
                "red_cmd": "true", "green_cmd": "true"}]}))
            reg0 = registry([entry("a", card="P15-X33", by=["P15-L07"])],
                            blocks=[], pieces=[], no_block=["P15-L08", "P15-L07", "P15-X33"])
            write(root, "docs/tasks/p15-1-x.json", json.dumps({"tasks": [mkcard("P15-L08", stage="1", tests=["tests/t.py"], owns=["impl.txt"])]}))
            write(root, "docs/tasks/p15-1-cross.json", json.dumps({"tasks": [mkcard("P15-X33", stage="1", kind="outer")]}))
            write(root, "docs/tasks/p15-1-l.json", json.dumps({"tasks": [mkcard("P15-L07", stage="1"), mkcard("P15-R12", stage="1")]}))
            write(root, "docs/tasks/blocks.json", json.dumps(reg0))
            if include_stub:
                write(root, "crates/agent-runner/src/db/x.rs", 'pub fn f() { stub!("P15-R12"); }\n')
            write(root, "tests/t.py", "def test_a():\n    assert True\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "base")
            git(root, "checkout", "-b", "task/P15-L08")
            write(root, "tests/t.py", "def test_a():\n    assert 1 == 1\ndef test_b():\n    assert 1 == 2\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "writer test commit")
            reg1 = json.loads(json.dumps(reg0))
            reg1["outer"][0]["by"].append("P15-R12")
            write(root, "docs/tasks/blocks.json", json.dumps(reg1))
            git(root, "add", "docs/tasks/blocks.json")
            if actor == "outer":
                git(root, "commit", "-m", "[P15-L08] add by", "-m", "Role: outer")
            else:
                git(root, "commit", "-m", "[P15-L08] add by")
            write(root, "impl.txt", "done\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P15-L08] impl")
            return root
        with tempfile.TemporaryDirectory() as tmp:
            root = setup(tmp, actor="outer")
            r = subprocess.run([sys.executable, "-I", str(CHECK_PATHS), "--task", "P15-L08",
                                "--base", "main", "--head", "HEAD", "--root", str(root)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            root = setup(tmp, actor="writer")
            r = subprocess.run([sys.executable, "-I", str(CHECK_PATHS), "--task", "P15-L08",
                                "--base", "main", "--head", "HEAD", "--root", str(root)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("the registry is changed by the outer author, not the writer", r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            root = setup(tmp, actor="outer", include_stub=False)
            r = subprocess.run([sys.executable, "-I", str(CHECK_PATHS), "--task", "P15-L08",
                                "--base", "main", "--head", "HEAD", "--root", str(root)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("no stub P15-R12 in this run", r.stdout + r.stderr)
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "failed", "output": "assertion failed"}]))
            g = run_outer(root, "gate", "--on", "linux", "--results",
                          str(root / "target/outer/results-linux.json"))
            self.assertEqual(g.returncode, 1, g.stdout + g.stderr)
            self.assertIn("no stub P15-R12 in this run", g.stdout + g.stderr)


class OuterOneRuleChecks(unittest.TestCase):
    """“在哪判、到没到期、占位对不对、算不算过”只有一处；四个命令各试一遍。"""
    ALL = ("linux", "macos", "windows")

    def report(self, root, by_system):
        for s, tests in by_system.items():
            write_results(root, f"target/outer/results/{s}.json", results(root, tests, system=s))
        r = run_outer(root, "report", "--dry-run", "--results", str(root / "target/outer/results"), "--sha", head(root))
        return r.stdout + r.stderr

    def test_report_needs_every_system_it_is_judged_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("everywhere"), entry("mac_only", block="graph", on=["macos"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"])
            ok = {"everywhere": "passed"}
            out = self.report(root, {"linux": ok, "macos": {**ok, "mac_only": "failed"}, "windows": ok})
            self.assertIn("block/books-1 success 1 of 1", out)
            self.assertIn("block/graph-1 pending 0 of 1", out)
            out = self.report(root, {"macos": {**ok, "mac_only": "passed"}, "windows": {}})
            self.assertIn("block/graph-1 success 1 of 1", out)
            self.assertRegex(out, r"block/books-1 pending 0 of 1.*no result from windows")
            for bad in ("ignored", "skipped"):
                out = self.report(root, {s: {"everywhere": bad} for s in self.ALL})
                self.assertIn("block/books-1 pending 0 of 1", out)

    def test_browser_checks_are_judged_on_linux_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            rel = "crates/agent-gateway/tests/ui/outer_x.py"
            root = outer_repo(tmp, [entry("page_opens")], outer_cards(), merged=["P15-L07"],
                              files={rel: "def test_page_opens():\n    assert True\n"})
            self.assertIn("block/books-1 success 1 of 1", self.report(root, {"linux": {"page_opens": "passed"}}))
            r = run_outer(root, "gate", "--on", "macos", "--results", make_red(root, "other", status="passed", system="macos"))
            self.assertIn('"page_opens" judged on linux', r.stdout)

    def test_split_pieces_report_their_own_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            piece = lambda i, *c: {"id": f"books-1-{i}", "block": "books", "stage": "1", "cards": list(c), "needs": []}
            es = [entry("a1", card="P15-X33", by=["P15-L07"]), entry("b1", card="P15-X33", by=["P15-L08"]),
                  entry("nobodys", card="P15-X33", by=["P15-T01"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07", "P15-L08", "P15-T01"],
                              reg_kw={"pieces": [piece(1, "P15-L07"), piece(2, "P15-L08")]})
            t = {"a1": "passed", "b1": "failed", "nobodys": "passed"}
            out = self.report(root, {s: t for s in self.ALL})
            self.assertIn("block/books-1-1 success 1 of 1", out)
            self.assertIn("block/books-1-2 pending 1 of 2; not green: b1", out)
            self.assertNotIn("block/books-1 ", out)

    def test_adding_a_card_to_a_python_check_is_possible(self):
        with tempfile.TemporaryDirectory() as tmp:
            rel = "tools/tests/outer_y.py"
            body = ("import unittest\nclass T(unittest.TestCase):\n    def test_ui_x(self):\n"
                    "        self.fail('not built yet: {}')\nif __name__ == '__main__':\n    unittest.main()\n")
            es = lambda *by: json.dumps(registry([entry("ui_x", by=by)]), ensure_ascii=False)
            root = outer_repo(tmp, [entry("ui_x")], outer_cards(), merged=["P15-L07"], branch="task/P15-X33",
                              files={rel: body.format("P15-R12")})
            make_red(root, "other", status="passed")
            r = run_outer(root, "gate", "--on", "linux")
            self.assertIn('ui_x needs P15-R12 too: add it to its "by" in this PR', r.stdout)
            write(root, "docs/tasks/blocks.json", es("P15-L07", "P15-R12"))
            r = run_outer(root, "gate", "--on", "linux")
            self.assertNotIn("no stub", r.stdout)
            write(root, rel, body.format("P15-R05"))
            r = run_outer(root, "gate", "--on", "linux")
            self.assertIn("no stub P15-R12 in this run", r.stdout)

    def test_mine_names_a_body_that_is_not_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            for late in (False, True):
                root = outer_repo(pathlib.Path(tmp) / str(late), [entry("no_body", late=late)], outer_cards(), merged=["P15-L07"])
                make_red(root, "other", status="passed")
                r = run_outer(root, "mine", "P15-X33", "--results", "target/outer/results-linux.json")
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertIn('"no_body": the body is not written yet', r.stdout)

    def test_broken_registry_stops_every_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("a")], outer_cards(), merged=["P15-L07"])
            write(root, "docs/tasks/blocks.json", "{broken")
            for cmd in (("gate",), ("filter", "--not-due"), ("mine", "P15-X33"), ("report", "--dry-run")):
                r = run_outer(root, *cmd)
                self.assertEqual(r.returncode, 1, cmd)
                self.assertIn("cannot read docs/tasks/blocks.json", r.stdout + r.stderr, cmd)

    def test_python_red_passes_the_same_stub_rule(self):
        block = ("======================================================================\nFAIL: test_ui_x (__main__.T.test_ui_x)\n"
                 "----------------------------------------------------------------------\nTraceback (most recent call last):\n"
                 "  File \"x.py\", line 3, in test_ui_x\nAssertionError: {}\n\n"
                 "----------------------------------------------------------------------\nRan 1 test in 0.001s\n\nFAILED (failures=1)\n")
        line = "FAILED tools/tests/outer_y.py::test_ui_x[chromium] - AssertionError: {}\n"
        for text in (block, line):
            for said, good in (("not built yet: P15-L07", True), ("not built yet: P15-X33", False),
                               ("not built yet: P15-R12", False), ("1 != 2", True)):
                with tempfile.TemporaryDirectory() as tmp:
                    cards = [c if c["id"] != "P15-X33" else mkcard("P15-X33", kind="outer", cases=[mkcase("ui_x", where="outer")],
                                                                   tests=["tools/tests/outer_y.py"]) for c in outer_cards()]
                    root = outer_repo(tmp, [entry("ui_x")], cards, branch="task/P15-X33")
                    write(root, "a.txt"); git(root, "add", "."); git(root, "commit", "-m", "test(P15-X33): first")
                    write(root, "target/tdd/first/python.log", text.format(said))
                    write_results(root, "target/tdd/first/junit.json", results(root, {"other": "passed"}))
                    r = run_outer(root, "proof", "--card", "P15-X33", "--first", "target/tdd/first")
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    got = json.loads((root / "target/tdd/proof.json").read_text(encoding="utf-8"))["cases"]["ui_x"]
                    self.assertEqual(got["status"], "failed", (said, got))
                    self.assertEqual(bool(got["assertion"]), good, (said, r.stdout, got))


class OuterWhereTheBodyLives(unittest.TestCase):
    """正文写在哪个文件、用什么跑、日志长什么样，四个命令看法要一样。"""

    def card(self, *names, **kw):
        kw.setdefault("tests", ["tests/scenarios/tests/outer_x33.rs"])
        return [c for c in outer_cards() if c["id"] != "P15-X33"] + [
            mkcard("P15-X33", kind="outer", cases=[mkcase(n, where="outer") for n in names], **kw)]

    def test_body_in_an_edited_test_file_counts_everywhere(self):
        with tempfile.TemporaryDirectory() as tmp:
            rust = "#[test]\nfn daily_items() {{ assert!({}); }}\n"
            root = outer_repo(tmp, [entry("daily_items")], self.card("daily_items", edits=["tests/scenarios/tests/daily.rs"]),
                              merged=["P15-L07"], files={"tests/scenarios/tests/daily.rs": rust.format("true"),
                                                         "tests/consumer/tests/other.rs": rust.format("true"),
                                                         "tests/scenarios/Cargo.toml": '[package]\nname = "scenarios"\n',
                                                         "tests/consumer/Cargo.toml": '[package]\nname = "consumer"\n'})
            res = [{"name": "daily_items", "binary": "scenarios::daily", "status": "passed", "output": ""}]
            write_results(root, "target/outer/results-linux.json", results(root, res))
            r = run_outer(root, "gate", "--on", "linux")
            self.assertNotIn("no test named", r.stdout)
            self.assertIn("books-1  1 of 1 green", r.stdout)
            self.assertEqual(run_outer(root, "mine", "P15-X33", "--results", "target/outer/results-linux.json").returncode, 0)
            write_results(root, "target/outer/results/linux.json", results(root, res))
            r = run_outer(root, "report", "--dry-run", "--results", "target/outer/results")
            self.assertIn("block/books-1 success 1 of 1", r.stdout)
            red = [{"name": "daily_items", "binary": "scenarios::daily", "status": "failed", "assertion": True,
                    "output": "thread 'daily_items' panicked at tests/scenarios/tests/daily.rs:2:20:\nassertion failed: false\n"}]
            write_results(root, "target/tdd/first/junit.json", results(root, red))
            git(root, "checkout", "-b", "task/P15-X33"); write(root, "a.txt"); git(root, "add", "."); git(root, "commit", "-m", "first")
            r = run_outer(root, "proof", "--card", "P15-X33", "--first", "target/tdd/first")
            self.assertNotIn("not in the first round", r.stdout)

    def test_python_files_run_the_way_they_are_written(self):
        m = outer_mod()
        case = "import unittest\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertTrue({})\n" \
               "if __name__ == '__main__':\n    unittest.main()\n"
        for text, cls, end in (("from unittest import mock\ndef test_x():\n    pass\n", None, "f.py::test_x"),
                               ("import unittest\nclass TestX:\n    def test_x(self):\n        pass\n", "TestX", "f.py::TestX::test_x"),
                               (case, "T", "T.test_x")):
            cmd = m["python_cmd"]("f.py", cls, "test_x", text)
            self.assertEqual((cmd[-1], "pytest" in cmd), (end, end != "T.test_x"), text)
        with tempfile.TemporaryDirectory() as tmp:
            for val, want in ((True, "passed"), (False, "failed")):
                res, _ = m["run_python_test"](pathlib.Path(tmp), write(tmp, f"test_{val}.py", case.format(val)), "T", "test_x", "linux", name="x")
                self.assertEqual(res["status"], want, res)

    def test_first_round_log_reads_every_shape_of_ok(self):
        read = outer_mod()["_python_log_results"]
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "python.log", "test_a (m.T.test_a) ... ok\ntest_b (m.T.test_b)\nSays what it does. ... ok\n"
                  "test_c (m.T.test_c) ... some output\nok\ntest_d (m.T.test_d)\nIt breaks. ... FAIL\ntest_e (m.T.test_e) ... skipped 'no'\n\n"
                  "======================================================================\nFAIL: test_d (m.T.test_d)\nIt breaks.\n"
                  "----------------------------------------------------------------------\nAssertionError: 1 != 2\n\n"
                  "----------------------------------------------------------------------\nRan 5 tests in 0.001s\n")
            got = {k: [x[0] for x in v] for k, v in read(pathlib.Path(tmp)).items()}
            self.assertEqual(got, {"a": ["passed"], "b": ["passed"], "c": ["passed"], "d": ["failed"], "e": ["skipped"]})

    def test_rust_panic_wins_over_a_printed_error_line(self):
        why = outer_mod()["_proof_assertion_reason"]
        out = "ERROR: the fake server said no\nthread 'a' panicked at crates/a/tests/b.rs:3:5:\nassertion `left == right` failed\n"
        self.assertEqual(why(out)[1], "")
        self.assertTrue(why(out)[0])
        self.assertTrue(why("ERROR: test_x (m.T.test_x)\nKeyError: 1\n")[1])

    def test_green_total_counts_only_what_this_run_judges(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a"), entry("n", on=["nightly"]), entry("h", on=["hand"]), entry("e", level="eval")]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"])
            make_red(root, "a", status="passed", output="")
            self.assertIn("books-1  1 of 1 green", run_outer(root, "gate", "--on", "linux").stdout)

    def test_unclear_call_counts_as_not_crossed(self):
        m = outer_mod()
        later = lambda log: f'pub fn later() {{ mark!("{log}"); }}\n'
        twin = lambda log: f'impl X {{ pub fn later(&self) {{ mark!("{log}"); }} }}\n'
        cases = [{"later.rs": later("approve::later")}, {"later.rs": later("approve::later"), "other.rs": twin("approve::later_x")},
                 {"later.rs": later("approve::one"), "other.rs": twin("approve::two")}]
        for i, files in enumerate(cases):
            with tempfile.TemporaryDirectory() as tmp:
                root = outer_repo(tmp, [], outer_cards(), files={
                    "crates/agent-runner/src/verify/frame.rs": "fn x() { approve::later(); }\n",
                    **{f"crates/agent-runner/src/approve/{k}": v for k, v in files.items()}})
                uncovered = m["compute_cross"](root, m["load_registry"](root), m["load_cards"](root), set())[0]
                self.assertEqual([t for _, t in uncovered], ["approve::later" if i else uncovered[0][1]], (files, uncovered))

    def test_first_round_replay_does_not_build_the_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            py = ("import unittest\nclass T(unittest.TestCase):\n    def test_ui_x(self):\n        self.fail('1 != 2')\n"
                  "if __name__ == '__main__':\n    unittest.main()\n")
            root = outer_repo(tmp, [entry("ui_x"), entry("in_rust")], outer_cards(), branch="task/P15-X33",
                              files={"tools/tests/outer_y.py": py, "tests/s/tests/r.rs": "#[test]\nfn in_rust() {}\n"})
            bindir = pathlib.Path(tmp) / "bin"
            cargo = write(bindir, "cargo", "#!/bin/sh\necho called >> \"$CARGO_LOG\"\n"); cargo.chmod(0o755)
            env = {"PATH": f"{bindir}:{os.environ['PATH']}", "CARGO_LOG": str(pathlib.Path(tmp) / "cargo.log")}
            r = run_outer(root, "mine", "P15-X33", "--python-only", env=env)
            self.assertIn("FAIL: test_ui_x", r.stdout)
            self.assertFalse((pathlib.Path(tmp) / "cargo.log").exists())
        text = (REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn('*"outer.py mine"*) extra=" --python-only" ;;', text)


class OuterNotesAndWiring(unittest.TestCase):
    def test_notes_gate_vars_bracket_and_suite_if(self):
        g = runpy.run_path(str(GATE))
        nightly = (REPO / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertEqual(g["provenance_errors"](nightly, release), [])
        bracket = nightly.replace("runs-on: ${{ matrix.os }}",
                                  "runs-on: ${{ vars['LINUX_RUNNER'] || 'ubuntu-24.04' }}", 1)
        self.assertNotEqual(bracket, nightly)
        self.assertTrue(g["provenance_errors"](bracket, release))
        # runner var in nightly must still be caught after comment stripping
        with_runner = nightly.replace("runs-on: ${{ matrix.os }}",
                                      "runs-on: ${{ vars.MAC_RUNNER || 'macos-15' }} # runner")
        self.assertTrue(g["provenance_errors"](with_runner, release))
        # suite step restricted to one system by if: is red
        bad = nightly.replace(
            "      - name: three-system full suite\n        run: cargo nextest run --workspace --all-targets --locked --no-tests=fail",
            "      - name: three-system full suite\n        if: matrix.os == 'ubuntu-24.04'\n        run: cargo nextest run --workspace --all-targets --locked --no-tests=fail")
        self.assertNotEqual(bad, nightly)
        errs = g["provenance_errors"](bad, release)
        self.assertTrue(errs, errs)

    def test_notes_check_tdd_label_gate(self):
        text = (REPO / "tools/check_tdd.py").read_text(encoding="utf-8")
        self.assertIn("test-change-ok", text)
        self.assertIn('check_labels', text)
        # both frozen checks consult labels at head
        self.assertRegex(text, r"first_frozen[\s\S]{0,400}test-change-ok")
        self.assertRegex(text, r"first_lines[\s\S]{0,400}test-change-ok")

    def test_ci_relay_and_outer_steps(self):
        ci = (REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("release/**", ci.split("on:", 1)[1].split("permissions:", 1)[0])
        self.assertIn("crates/*/tests/*/os_*.rs", ci)
        # task-branch passes GH_TOKEN and declares permissions
        tb = ci.split("  task-branch:", 1)[1].split("\n  model:", 1)[0]
        self.assertIn("GH_TOKEN: ${{ github.token }}", tb)
        self.assertIn("issues: read", tb)
        self.assertIn("pull-requests: read", tb)
        self.assertIn("check_tdd.py", tb)
        self.assertNotIn("if [ -f target/tdd/proof.json", tb)
        muts = ci.split("  mutants:", 1)[1]
        self.assertRegex(muts, r"(?m)^\s*(?:run: )?.*check_tdd\.py.*--proof target/tdd/proof\.json")
        self.assertIn("outer.py proof", muts)
        self.assertIn("download first-round junit", muts)
        # three systems have own outer step; nightly has one too
        for name in ("linux", "macos", "windows"):
            self.assertIn(f"outer.py gate --on {name}", ci)
        nightly = (REPO / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        self.assertIn("outer.py gate --on nightly", nightly)
        # original commands intact
        self.assertIn("cargo nextest run --workspace --all-targets --locked --no-tests=fail --profile ci", ci)
        self.assertIn("cargo nextest run --workspace --all-targets --locked --no-tests=fail", nightly)
        # non-due outer checks run in a separate pass that does not block the suite
        self.assertIn("outer.py filter", ci)
        # docs and registry copy: tasks may only add real card ids to by, same count/order/other bytes
        prop = json.loads((REPO / "docs/proposals/p15/blocks.json").read_text(encoding="utf-8"))
        task = json.loads((REPO / "docs/tasks/blocks.json").read_text(encoding="utf-8"))
        self.assertEqual(set(prop), set(task))
        real_cards = set()
        for f in (REPO / "docs/tasks").glob("*.json"):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue
            for t in d.get("tasks") or []:
                if isinstance(t, dict) and t.get("id"):
                    real_cards.add(t["id"])
        for f in (REPO / "docs/proposals/p15/batch0-cards.json",):
            if f.is_file():
                for t in json.loads(f.read_text(encoding="utf-8")).get("tasks") or []:
                    if isinstance(t, dict) and t.get("id"):
                        real_cards.add(t["id"])
        self.assertEqual(_load(OUTER)["blocks_copy_errors"](prop, task, real_cards), [])
        schema = (REPO / "docs/tasks/SCHEMA.md").read_text(encoding="utf-8")
        self.assertIn("blocks.json", schema)
        doc = (REPO / "docs/04-spec/16-ci-and-gates.md").read_text(encoding="utf-8")
        self.assertIn("outer", doc)
        # spec include stays in sync
        r = subprocess.run([sys.executable, "-I", str(TOOLS / "spec_include.py"), "--check"],
                           cwd=REPO, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)



class OuterOwnerDecisionsChecks(unittest.TestCase):
    def test_filter_counts_every_registered_check_on_three_systems(self):
        entries = [
            entry("a_notdue", on=["linux"], block="books", stage="1", by=["P15-L09"]),
            entry("b_macos", on=["macos"], block="books", stage="1", by=["P15-L08"]),
            entry("f_linux", on=["linux"], block="books", stage="1", by=["P15-L08"]),
            entry("c_nightly", on=["nightly"], block="books", stage="1", by=["P15-L08"]),
            entry("d_hand", on=["hand"], block="books", stage="1", by=["P15-L08"]),
            entry("e_eval", level="eval", block="books", stage="1", by=["P15-L08"]),
        ]
        cards = outer_cards() + [mkcard("P15-L08", stage="1"), mkcard("P15-L09", stage="1"),
                                 mkcard("P15-X33", stage="1", kind="outer")]
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, entries, cards, merged=["P15-L08", "P15-X33"],
                              branch="task/P15-L09")
            for system, judged in (("linux", 1), ("macos", 1), ("windows", 0)):
                r = run_outer(root, "filter", "--on", system, "--not-due", "--merged", "P15-L08")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                m = re.search(r"登记 (\d+) 条，这一遍判 (\d+) 条，排除 (\d+) 条", r.stderr)
                self.assertIsNotNone(m, r.stderr)
                total, j, e = map(int, m.groups())
                self.assertEqual(total, 6)
                self.assertEqual(j, judged, (system, r.stderr))
                self.assertEqual(j + e, total)
                self.assertIn("test(/(^|::)", r.stdout)

    def test_python_outer_check_runs_green_and_negative(self):
        cards = outer_cards() + [mkcard("P15-L08", stage="1"), mkcard("P15-L09", stage="1"),
                                 mkcard("P15-X33", stage="1", kind="outer")]
        files = {
            "tools/tests/test_outer_py.py": (
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_py_green(self):\n        pass\n"
                "    def test_py_skip(self):\n        print('skipped: no docker here')\n"
                "    def test_py_fail(self):\n        self.fail('boom')\n"
                "unittest.main()\n"
            ),
            "crates/agent-gateway/tests/ui/test_ui_outer.py": (
                "import unittest\nclass U(unittest.TestCase):\n"
                "    def test_ui_check(self):\n        pass\nunittest.main()\n"
            ),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("py_green", on=["linux"], by=["P15-L08"])], cards,
                              merged=["P15-L08", "P15-X33"], branch="task/P15-L09", files=files)
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-L08,P15-X33")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            reg = registry([entry("py_skip", on=["linux"], by=["P15-L08"]),
                            entry("py_fail", on=["linux"], by=["P15-L08"])])
            blocks_file(root, reg)
            write(root, "m.txt", "x\n")
            # re-init results not needed; python checks run directly
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-L08,P15-X33")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("py_skip", out)
            self.assertIn("py_fail", out)
            blocks_file(root, registry([entry("ui_check", on=["macos"], by=["P15-L08"])]))
            r = run_outer(root, "gate", "--on", "macos", "--merged", "P15-L08,P15-X33")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("judged on linux", r.stdout + r.stderr)
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-L08,P15-X33")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_cross_block_without_marker_red_for_new_card_not_old(self):
        entries = [entry("a", on=["linux"], block="books", stage="1", by=["P15-L08"])]
        cards = outer_cards() + [mkcard("P15-L08", stage="1"), mkcard("P15-L09", stage="1"),
                                 mkcard("P15-X33", stage="1", kind="outer"),
                                 mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/foo.rs"]),
                                 mkcard("P15-V01", stage="1", owns=["crates/agent-runner/src/verify/frame.rs"])]
        with tempfile.TemporaryDirectory() as tmp:
            files = {
                "crates/agent-runner/src/verify/frame.rs": "fn x() { foo::bar(); }\n",
                "crates/agent-runner/src/foo.rs": "pub fn bar() {}\n",
                "crates/agent-runner/src/other.rs": "pub fn bar() { foo::bar(); }\n",
            }
            root = outer_repo(tmp, entries, cards, merged=["P15-L08", "P15-X33", "P15-L03", "P15-V01"],
                              branch="task/P15-L09", files=files,
                              reg_kw={"areas": {"verify": ["crates/agent-runner/src/verify/*"],
                                                "ledger": ["crates/agent-runner/src/foo.rs"]}})
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}]))
            # 06:08 定案：没有记号不再红；只认记号，不猜
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-L08,P15-X33,P15-L03,P15-V01")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        old_cards = [c for c in cards if c["id"] not in ("P15-L03", "P15-V01")]
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, entries, old_cards, merged=["P15-L08", "P15-X33"],
                              branch="task/P15-L09", files={
                                  "crates/agent-runner/src/verify/frame.rs": "fn x() { foo::bar(); }\n",
                                  "crates/agent-runner/src/foo.rs": "pub fn bar() {}\n"},
                              reg_kw={"areas": {"verify": ["crates/agent-runner/src/verify/*"],
                                                "ledger": ["crates/agent-runner/src/foo.rs"]}})
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}]))
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-L08,P15-X33")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            b = outer_mod()
            cross = b["compute_cross"](root, b["load_registry"](root), b["load_cards"](root), {"P15-L08", "P15-X33"})
            self.assertEqual(len(cross), 5)

class OuterOwner0608Checks(unittest.TestCase):
    def test_0608_markers_only_and_removed_marker_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {
                "crates/agent-runner/src/db/end.rs": "use crate::budget::close;\nfn x() { budget::close(); }\n",
                "crates/agent-runner/src/budget/close.rs":
                    'seam!(CLOSE_SEAM: "budget::close", fn() -> ());\npub fn close() { via!(CLOSE_SEAM); }\n',
                "crates/agent-runner/src/budget/other.rs": "pub fn other() {}\n",
            }
            cards = outer_cards() + [
                mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/end.rs"]),
                mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/close.rs"]),
            ]
            root = outer_repo(tmp, [entry("a", by=["P15-R01", "P15-L03"])], cards,
                              merged=["P15-R01", "P15-L03"], branch="task/P15-L09", files=files)
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}]))
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-R01,P15-L03")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("not crossed yet", r.stdout + r.stderr)
            # no marker: same shape without marker must not become red or uncovered
            files2 = {
                "crates/agent-runner/src/db/end.rs": "use crate::budget::close;\nfn x() { budget::close(); }\n",
                "crates/agent-runner/src/budget/close.rs": "pub fn close() {}\n",
            }
            root2 = outer_repo(pathlib.Path(tmp) / "2", [entry("a", by=["P15-R01", "P15-L03"])], cards,
                               merged=["P15-R01", "P15-L03"], branch="task/P15-L09", files=files2)
            write_results(root2, "target/outer/results-linux.json",
                          results(root2, [{"name": "a", "status": "passed", "output": ""}]))
            r2 = run_outer(root2, "gate", "--on", "linux", "--merged", "P15-R01,P15-L03")
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            self.assertNotIn("跨块的函数没有记号", r2.stdout + r2.stderr)
        # main has marker; PR keeps function but removes marker -> red
        with tempfile.TemporaryDirectory() as tmp:
            files = {
                "crates/agent-runner/src/budget/close.rs": 'pub fn close() { mark!("budget::close"); }\n',
            }
            cards = outer_cards() + [mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/close.rs"]),
                                     mkcard("P15-L09", stage="1")]
            root = outer_repo(tmp, [], cards, merged=[], files=files)
            git(root, "checkout", "-b", "task/P15-L09")
            write(root, "crates/agent-runner/src/budget/close.rs", "pub fn close() {}\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "remove marker")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-L03")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("记号没了", r.stdout + r.stderr)
            self.assertIn("budget::close", r.stdout + r.stderr)
            # function deleted -> not red
            write(root, "crates/agent-runner/src/budget/close.rs", "pub fn renamed() {}\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "delete function")
            write_results(root, "target/outer/results-linux.json", results(root, []))
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-L03")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("记号没了", r.stdout + r.stderr)

    def test_0608_area_fallback_and_ambiguous_area_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            areas = {"verify": ["crates/agent-runner/src/verify/*",
                                 "crates/agent-runner/src/mixed/a.rs"],
                     "ledger": ["crates/agent-runner/src/budget/*",
                                "crates/agent-runner/src/mixed/b.rs"]}
            files = {
                "crates/agent-runner/src/budget/close.rs": 'pub fn close() { mark!("budget::close"); }\n',
                "crates/agent-runner/src/verify/old.rs": "pub fn old() {}\n",
                "crates/agent-runner/src/verify/moved.rs": "use crate::budget::close;\nfn x() { budget::close(); }\n",
                "crates/agent-runner/src/mixed/a.rs": "pub fn a() {}\n",
                "crates/agent-runner/src/mixed/b.rs": "pub fn b() {}\n",
                "crates/agent-runner/src/mixed/new.rs": "use crate::budget::close;\nfn x() { budget::close(); }\n",
            }
            cards = outer_cards() + [
                mkcard("P15-V01", stage="1", owns=["crates/agent-runner/src/verify/moved.rs"]),
                mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/close.rs"]),
            ]
            root = outer_repo(tmp, [entry("a", by=["P15-V01", "P15-L03"])], cards,
                              merged=["P15-V01", "P15-L03"], branch="task/P15-L09", files=files,
                              reg_kw={"areas": areas})
            write_results(root, "target/outer/results-linux.json",
                          results(root, [{"name": "a", "status": "passed", "output": ""}]))
            b = outer_mod()
            cross = b["compute_cross"](root, b["load_registry"](root), b["load_cards"](root),
                                       {"P15-V01", "P15-L03"})
            self.assertTrue(any(c.endswith("verify/moved.rs") for c, _t in cross[0]), cross[0])
            self.assertTrue(any("mixed/new.rs" in m for m in cross[2]), cross[2])
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-V01,P15-L03")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("area ambiguous", r.stdout + r.stderr)

    def test_0608_results_match_binary_and_full_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {
                "crates/agent-runner/tests/books/main.rs": "fn a() {}\n",
                "crates/agent-runner/src/budget/close.rs": "pub fn close() {}\n",
            }
            cards = outer_cards() + [mkcard("P15-L08", stage="1")]
            root = outer_repo(tmp, [entry("a", by=["P15-L08"])], cards,
                              merged=["P15-L08"], branch="task/P15-L09", files=files)
            commit = head(root)
            def write_res(tests):
                write_results(root, "target/outer/results-linux.json",
                              {**results(root, tests), "commit": commit})
            write_res([{"name": "a", "binary": "agent-runner::books", "status": "failed", "output": "boom"}])
            r = run_outer(root, "gate", "--on", "linux", "--results",
                          str(root / "target/outer/results-linux.json"), "--merged", "P15-L08")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            # passing result from another binary must not hide the failing registered binary
            write_res([
                {"name": "a", "binary": "agent-runner::books", "status": "failed", "output": "boom"},
                {"name": "a", "binary": "other::books", "status": "passed", "output": ""},
            ])
            r = run_outer(root, "gate", "--on", "linux", "--results",
                          str(root / "target/outer/results-linux.json"), "--merged", "P15-L08")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("is red again", r.stdout + r.stderr)
            # only other binary result -> not green
            write_res([{"name": "a", "binary": "other::books", "status": "passed", "output": ""}])
            r = run_outer(root, "gate", "--on", "linux", "--results",
                          str(root / "target/outer/results-linux.json"), "--merged", "P15-L08")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('no test named "a"', r.stdout + r.stderr)
            # registered binary passes
            write_res([{"name": "a", "binary": "agent-runner::books", "status": "passed", "output": ""}])
            r = run_outer(root, "gate", "--on", "linux", "--results",
                          str(root / "target/outer/results-linux.json"), "--merged", "P15-L08")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_0608_real_registry_and_source_zero_marker_errors(self):
        b = outer_mod()
        self.assertEqual(b["marker_removed_errors"](REPO), [])
        reg = b["load_registry"](REPO)
        cards = b["load_cards"](REPO)
        cross = b["compute_cross"](REPO, reg, cards, set(cards))
        self.assertTrue(len(cross) == 5)


def _load_outer_test_helpers():
    return sys.modules[__name__]


def _git(root, *args):
    return subprocess.run(["git", *GIT_ID, *args], cwd=root, capture_output=True, text=True)


def _write(root, rel, text="x\n"):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


_MODULES = {}
def _load(path):
    key = str(path)
    if key not in _MODULES:
        spec = importlib.util.spec_from_file_location("x49_mod_" + path.stem, str(path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MODULES[key] = mod.__dict__
    return _MODULES[key]


class X49ReviewFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = _load_outer_test_helpers()

    def test_5084189680_gate_evidence_requires_candidate_ancestor_for_2a(self):
        mod = _load(PLAN)
        _orig_mc = mod["_main_ci_green"]
        mod["_main_ci_green"] = lambda root, card: True
        self.addCleanup(lambda: mod.__setitem__("_main_ci_green", _orig_mc))

        def make(root, ancestor):
            root.mkdir(parents=True, exist_ok=True)
            _git(root, "init", "-b", "main")
            _write(root, "crates/agent-cli/src/lib.rs", "pub fn f() {}\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "candidate")
            cand = _git(root, "rev-parse", "HEAD").stdout.strip()
            if ancestor:
                _write(root, "docs/gates/2A.md", f"Result: pass\nCommit: {cand}\n")
                _git(root, "add", ".")
                _git(root, "commit", "-m", "[P15-X01] gate")
            else:
                _git(root, "checkout", "--orphan", "gate-only")
                _git(root, "rm", "-rf", "--ignore-unmatch", ".")
                _write(root, "docs/gates/2A.md", f"Result: pass\nCommit: {cand}\n")
                _git(root, "add", ".")
                _git(root, "commit", "-m", "[P15-X01] gate")
            at = _git(root, "rev-parse", "HEAD").stdout.strip()
            _git(root, "update-ref", "refs/remotes/origin/main", at)
            return mod["_gate_evidence_ok"](pathlib.Path(root), {"id": "P15-X01", "stage": "2A"})

        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(make(pathlib.Path(tmp) / "good", True))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(make(pathlib.Path(tmp) / "bad", False))

    def test_5084189693_merge_conflict_elsewhere_still_checks_outer_role(self):
        mod = _load(CHECK_PATHS)

        def make(tmp, role):
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            _git(root, "init", "-b", "main")
            reg0 = {"outer": [{"name": "a", "card": "P15-X33", "by": ["P15-L07"], "stage": "1"}],
                    "blocks": [], "pieces": [], "no_block": []}
            reg1 = copy.deepcopy(reg0)
            reg1["outer"][0]["by"].append("P15-R12")
            cards = {"tasks": [{"id": "P15-R12"}, {"id": "P15-L07"}, {"id": "P15-L08"}, {"id": "P15-X33"}]}
            _write(root, "docs/tasks/blocks.json", json.dumps(reg0))
            _write(root, "docs/tasks/p15-1-x.json", json.dumps(cards))
            _write(root, "crates/agent-runner/src/db/x.rs", 'pub fn f() { stub!("P15-R12"); }\n')
            _write(root, "README.md", "base\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "base")
            _git(root, "checkout", "-b", "task/P15-L08")
            _write(root, "README.md", "feature\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "[P15-L08] feature")
            _git(root, "checkout", "main")
            _git(root, "checkout", "-b", "other")
            _write(root, "README.md", "other\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "[P15-L07] other readme")
            _write(root, "docs/tasks/blocks.json", json.dumps(reg1))
            _git(root, "add", ".")
            _git(root, "commit", "-m", "[P15-L07] add by\n\nRole: outer")
            _git(root, "checkout", "task/P15-L08")
            r = _git(root, "merge", "other")
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            _write(root, "README.md", "merged\n")
            _git(root, "add", ".")
            msg = "[P15-L08] merge other" + ("\n\nRole: outer" if role else "")
            _git(root, "commit", "-m", msg)
            errors, allowed = mod["_outer_registry_errors"](root, "main", "HEAD", "P15-L08", {"id": "P15-L08"})
            return errors, allowed

        with tempfile.TemporaryDirectory() as tmp:
            errors, ok = make(tmp, True)
            self.assertEqual(errors, [])
            self.assertTrue(ok)
        with tempfile.TemporaryDirectory() as tmp:
            errors, ok = make(tmp, False)
            self.assertIn("the registry is changed by the outer author, not the writer", errors)
            self.assertFalse(ok)

    def test_5084189710_not_due_filter_skips_eval_nightly_and_other_systems(self):
        ot = self.helpers
        entries = [
            ot.entry("due_linux", on=["linux"], by=["P15-L08"]),
            ot.entry("wait_linux", on=["linux"], by=["P15-L09"]),
            ot.entry("mac_only", on=["macos"], by=["P15-L08"]),
            ot.entry("night_only", on=["nightly"], by=["P15-L08"]),
            ot.entry("eval_only", on=["linux"], level="eval", by=["P15-L08"]),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = ot.outer_repo(tmp, entries, ot.outer_cards(), merged=["P15-L08", "P15-X33"],
                                 branch="task/P15-L09")
            r = ot.run_outer(root, "filter", "--on", "linux", "--not-due", "--merged", "P15-L08")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("wait_linux", r.stdout)
            for bad in ("due_linux", "mac_only", "night_only", "eval_only"):
                self.assertNotIn(bad, r.stdout)

    def test_5084189736_plan_card_os_defaults_to_linux_only(self):
        mod = _load(PLAN)
        reg = {"outer": [{"name": "r1", "by": ["P15-X01"]},
                          {"name": "r2", "by": ["P15-X01"], "on": ["macos"]}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root, "docs/tasks/blocks.json", json.dumps(reg))
            P = types.SimpleNamespace(root=root,
                                      p15_all={"P15-X01": {"title": "t", "stage": "1", "kind": "worker", "what": "w"}})
            out, errs = mod["render_p15_card"](P, "P15-X01")
            self.assertEqual(errs, [])
            section = out.split("## os\n", 1)[1].split("\n## ", 1)[0]
            lines = [x.strip() for x in section.splitlines() if x.strip()]
            self.assertIn("- linux", lines)
            self.assertNotIn("- windows", lines)
            self.assertIn("- macos", lines)
            # an explicit os list still keeps its own platforms
            P.p15_all["P15-X01"]["os"] = ["windows"]
            out2, _ = mod["render_p15_card"](P, "P15-X01")
            section2 = out2.split("## os\n", 1)[1].split("\n## ", 1)[0]
            lines2 = [x.strip() for x in section2.splitlines() if x.strip()]
            self.assertIn("- windows", lines2)
            self.assertNotIn("- linux", lines2)

    def test_5084189759_report_bridge_registry_uses_root(self):
        mod = _load(OUTER)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root, "docs/proposals/p15/check_how.py",
                   "def bridge_jobs():\n    return [{'suite':'bridge','owner':'P15-X33','providers':['P15-T37'],"
                   "'first_due':'3','selector':'test_custom_root','file':'tests/x.rs','systems':['linux'],"
                   "'groups':['real'],'goal':'g','negative':'n','evidence_schema':'job-v2'}]\n")
            rows = mod["_bridge_rows"](root)
            self.assertEqual([r.get("selector") for r in rows], ["test_custom_root"])
            empty = root.parent / (root.name + "-empty")
            empty.mkdir()
            fallback = mod["_bridge_rows"](empty)
            self.assertIn("test_bridge_published", [r.get("selector") for r in fallback])

    def test_5084189768_plain_panic_is_not_an_assertion_red(self):
        mod = _load(OUTER)
        reason = mod["_proof_assertion_reason"]
        text, why = reason("thread 'main' panicked at src/main.rs:10:5:\nboom\n")
        self.assertEqual(text, "")
        self.assertEqual(why, "panic is not an assertion: boom")
        text2, why2 = reason("thread 'main' panicked at src/main.rs:10:5:\nassertion `left == right` failed\n")
        self.assertTrue(text2)
        self.assertEqual(why2, "")

    def test_5084189781_jobs_parity_does_not_include_block_status(self):
        mod = _load(GATE)
        self.assertNotIn("block-status", mod["JOBS_PARITY"])
        for name in ("fmt", "plan", "test ubuntu-24.04"):
            self.assertIn(name, mod["JOBS_PARITY"])
        self.assertIn("block-status", (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))

    def test_5084189834_nightly_outer_gate_has_cancelled_guard(self):
        text = NIGHTLY.read_text(encoding="utf-8")
        lines = text.splitlines()
        def script(step_name, inline=False):
            i = next(k for k, l in enumerate(lines) if l.strip() == f"- name: {step_name}")
            j = next(k for k in range(i + 1, len(lines)) if lines[k].strip().startswith("run:"))
            if inline:
                return lines[j].split("run:", 1)[1].strip()
            out = []
            for l in lines[j + 1:]:
                if l.strip() and len(l) - len(l.lstrip()) <= 8:
                    break
                out.append(l[10:] if len(l) >= 10 else "")
            return "\n".join(out)
        suite = script("three-system full suite", True)
        gate = script("outer.py gate (nightly)").replace("${{ matrix.os }}", "ubuntu-24.04")
        self.assertIn("OA_SUITE_RED=yes", suite)
        for s_rc, g_rc, ok in ((1, 0, False), (0, 1, False), (1, 1, False), (0, 0, True)):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                (root / "bin").mkdir()
                (root / "bin/cargo").write_text(f"#!/bin/sh\nexit {s_rc}\n")
                (root / "bin/python3").write_text(f"#!/bin/sh\ntouch {root}/gate_ran\nexit {g_rc}\n")
                for f in (root / "bin/cargo", root / "bin/python3"):
                    f.chmod(0o755)
                envf = root / "env.sh"
                env = {"PATH": f"{root}/bin:/usr/bin:/bin", "GITHUB_ENV": str(envf), "OA_SEAM_LOG": ""}
                r = subprocess.run(["bash", "-eo", "pipefail", "-c", suite], cwd=root, env=env, capture_output=True, text=True)
                if r.returncode == 0:
                    env2 = dict(env)
                    if envf.is_file():
                        env2["OA_SUITE_RED"] = "yes" if "OA_SUITE_RED=yes" in envf.read_text() else "no"
                    r = subprocess.run(["bash", "-eo", "pipefail", "-c", gate], cwd=root, env=env2, capture_output=True, text=True)
                self.assertEqual(r.returncode == 0, ok, (s_rc, g_rc, r.stdout, r.stderr, text))
                self.assertTrue((root / "gate_ran").exists() if s_rc else True)
                if s_rc:
                    self.assertTrue((root / "gate_ran").exists(), "suite red skipped gate")

    def test_5084189781_nightly_provenance_rejects_bad_guards(self):
        g = runpy.run_path(str(GATE))
        nightly = NIGHTLY.read_text(encoding="utf-8")
        release = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertEqual(g["provenance_errors"](nightly, release), [])
        bad = nightly.replace("--no-tests=fail --profile ci", "--no-tests=pass --profile ci", 1)
        self.assertNotEqual(bad, nightly)
        self.assertTrue(g["provenance_errors"](bad, release))
        bad2 = nightly.replace('          [ "${OA_SUITE_RED:-no}" = no ]\n', '', 1)
        self.assertNotEqual(bad2, nightly)
        self.assertTrue(g["provenance_errors"](bad2, release))
        bad3 = nightly.replace("      - name: outer.py gate (nightly)\n        run:",
                               "      - name: outer.py gate (nightly)\n        continue-on-error: true\n        run:", 1)
        self.assertNotEqual(bad3, nightly)
        self.assertTrue(g["provenance_errors"](bad3, release))

    def test_every_due_eval_is_on_the_gate_list(self):
        gate = runpy.run_path(str(GATE))
        outer = runpy.run_path(str(OUTER))
        for st in ("1", "2A", "2B", "3", "4", "5"):
            info = gate["_scene_due_cases"](REPO, st)
            expect = {(sid, fn) for sid, fn, *_ in outer["due_eval_entries"](REPO, st)}
            got = {(sid, fn) for sid, fn in info["due"]["linux"] if sid.startswith("outer:")}
            self.assertEqual(expect, got, st)

    def test_jobs_prints_the_eval_line_and_broken_blocks_json_is_red(self):
        gate = runpy.run_path(str(GATE))
        lines = gate["outer_eval_lines"](REPO)
        self.assertTrue(any(l.startswith("judged at the batch gate:") for l in lines), lines)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root, "docs/tasks/blocks.json", "{broken")
            with self.assertRaises(Exception):
                gate["outer_eval_lines"](root)

    def test_python_test_that_cannot_start_or_times_out_is_not_an_assertion_red(self):
        outer = _load(OUTER)
        orig = outer["subprocess"].run
        for exc in (OSError("cannot start"), subprocess.TimeoutExpired("cmd", 1)):
            outer["subprocess"].run = lambda *a, **k: (_ for _ in ()).throw(exc)
            try:
                res, why = outer["run_python_test"](REPO, pathlib.Path("x.py"), None, "test_x", "linux")
            finally:
                outer["subprocess"].run = orig
            self.assertEqual(res["status"], "error")
            self.assertNotEqual(outer["classify_result"](res, "test_x").get("state"), "red")

    def test_bad_card_id_in_blocks_json_is_named_not_a_traceback(self):
        plan = _load(PLAN)
        for cid in ([], {}, 3):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                _write(root, "docs/tasks/blocks.json", json.dumps({"outer": [{"name": "a", "card": cid, "by": []}]}))
                errs = plan["blocks_scope_errors"](root, {})
                self.assertTrue(any("unknown card" in str(e) for e in errs), (cid, errs))

    def test_5084189852_mine_rejects_wrong_tree_or_system(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _git(root, "init", "-b", "main")
            _write(root, "x.txt", "x\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "base")
            head = _git(root, "rev-parse", "HEAD").stdout.strip()
            tree = _git(root, "rev-parse", "HEAD^{tree}").stdout.strip()
            cmd = [sys.executable, "-I", str(OUTER), "--root", str(root), "--merged", "P15-X33",
                   "mine", "P15-X33", "--on", "linux"]

            def run(data):
                _write(root, "target/outer/results-linux.json", json.dumps(data))
                return subprocess.run(cmd, capture_output=True, text=True)

            ok = run({"commit": head, "tree": tree, "system": "linux", "tests": []})
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            bad_tree = run({"commit": head, "tree": "0" * 40, "system": "linux", "tests": []})
            self.assertEqual(bad_tree.returncode, 1, bad_tree.stdout + bad_tree.stderr)
            self.assertIn("these results are for another tree", bad_tree.stdout + bad_tree.stderr)
            bad_sys = run({"commit": head, "tree": tree, "system": "windows", "tests": []})
            self.assertEqual(bad_sys.returncode, 1, bad_sys.stdout + bad_sys.stderr)
            self.assertIn("these results are for another system", bad_sys.stdout + bad_sys.stderr)

class X49LateGateTests(unittest.TestCase):
    def _stage(self, tmp, outcome=None, readme=None):
        tc = _load(TOOLS / "tests" / "test_checks.py")
        h = object.__new__(tc["X56BatchGateChecks"])
        info = h._build_raw_stage(tmp, "1")
        root, sd = info["root"], info["stage_dir"]
        h._write(root, "tools/outer.py", (TOOLS / "outer.py").read_text(encoding="utf-8"))
        h._write(root, "docs/tasks/_p15-scenes.json", json.dumps({"scenes": []}))
        h._write(root, "docs/tasks/blocks.json", json.dumps({"outer": [
            {"name": "test_one_real", "level": "eval", "card": "P15-X99", "stage": "1", "by": []}]}))
        h._write(root, "docs/tasks/p15-1-cross.json", json.dumps({"tasks": [
            {"id": "P15-X99", "stage": "1", "cases": [{"name": "test_one_real"}]}]}))
        if outcome:
            for sysname in ("linux", "macos", "windows"):
                raw = sd / f"step1-{sysname}.raw.log"
                raw.write_text(raw.read_text(encoding="utf-8") + f"        {outcome} [   0.100s] test_one_real\n", encoding="utf-8")
            h._refresh_raw_artifacts(info)
        if readme is not None:
            (root / "README.md").write_text(f"Not checked with real models: {readme}\n", encoding="utf-8")
        proc = h._run_stage(info, "1")
        return proc, h._out(proc)

    def test_failed_real_model_result_is_red_even_if_readme_says_not_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._stage(tmp, outcome="FAIL", readme="test_one_real")
            self.assertEqual(proc.returncode, 1, out)
            self.assertIn("outer:P15-X99", out)

    def test_passed_real_model_result_needs_no_readme_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._stage(tmp, outcome="PASS", readme=None)
            self.assertEqual(proc.returncode, 0, out)
            self.assertNotIn("not disclosed", out)

    def test_missing_real_model_result_needs_a_readme_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._stage(tmp, outcome=None, readme=None)
            self.assertEqual(proc.returncode, 1, out)
            self.assertIn("outer:P15-X99", out)
            self.assertIn("not disclosed in README", out)
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = self._stage(tmp, outcome=None, readme="test_one_real")
            self.assertEqual(proc.returncode, 0, out)

    def test_stub_spellings_are_all_found(self):
        cp = runpy.run_path(str(TOOLS / "check_paths.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            subprocess.run(["git", "init", "-b", "main"], cwd=root, capture_output=True, check=True)
            files = {
                "crates/a/src/ok.rs": 'fn a() { stub! ( "P15-R12" ); }\n',
                "crates/a/src/raw.rs": 'fn b() { stub!( r"P15-R13" ); }\n',
                "crates/a/src/comment.rs": '// stub!("P15-R14")\n/* /* */ stub!("P15-R15") */\nfn c() {}\n',
                "crates/a/src/string.rs": 'fn d() { let _ = "stub!(\"P15-R16\")"; }\n',
                "crates/a/src/url.rs": 'fn e() { let _ = "http://x"; stub!("P15-R17"); }\n',
                "crates/a/src/args.rs": 'fn f() { stub!("P15-R18", false); stub!(\n        "P15-R19", Vec::new()\n    ); /* stub!("P15-R20", false) */ let _ = "stub!(\"P15-R21\", false)"; stub!("P15-R22x", false); }\n',
            }
            for rel, text in files.items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text(text, encoding="utf-8")
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "add", "."], cwd=root, capture_output=True, check=True)
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "x"], cwd=root, capture_output=True, check=True)
            got = cp["_rust_stub_cards"](root, "HEAD", {"P15-R12", "P15-R13", "P15-R14", "P15-R15", "P15-R16", "P15-R17", "P15-R18", "P15-R19", "P15-R20", "P15-R21", "P15-R22"})
            self.assertEqual(got, {"P15-R12", "P15-R13", "P15-R17", "P15-R18", "P15-R19"})




class X49Round3Checks(unittest.TestCase):
    def test_history_state_ignores_branch_titles_but_keeps_branch_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            _write(root, "docs/tasks/blocks.json", json.dumps({"outer": []}))
            _git(root, "init", "-b", "main")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "[P15-K01] main")
            _git(root, "update-ref", "refs/remotes/origin/main", "main")
            _git(root, "checkout", "-b", "task/P15-K07")
            _git(root, "commit", "--allow-empty", "-m", "[P15-K07] work")
            _git(root, "commit", "--allow-empty", "-m", "[P15-K06] fake")
            mod = _load(OUTER)
            merged, err = mod["history_state"](root)
            self.assertIsNone(err)
            self.assertEqual(merged, {"P15-K01", "P15-K07"})

    def test_single_json_result_missing_metadata_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", by=["P15-L07"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"], branch="task/P15-L07")
            p = root / "target/outer/results-linux.json"
            make_red(root, "a")
            data = json.loads(p.read_text(encoding="utf-8"))
            for k in ("commit", "tree", "system"):
                data.pop(k, None)
            p.write_text(json.dumps(data), encoding="utf-8")
            r = run_outer(root, "gate", "--results", str(p))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("results-linux.json has no", out)


    def test_branch_that_merged_main_counts_the_new_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            _write(root, "docs/tasks/blocks.json", json.dumps({"outer": []}))
            _git(root, "init", "-b", "main")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "[P15-K01] main")
            _git(root, "checkout", "-b", "task/P15-K07")
            _git(root, "commit", "--allow-empty", "-m", "[P15-K07] work")
            _git(root, "checkout", "main")
            _git(root, "commit", "--allow-empty", "-m", "[P15-K02] main")
            _git(root, "commit", "--allow-empty", "-m", "[P15-K03] main")
            _git(root, "update-ref", "refs/remotes/origin/main", "main")
            _git(root, "checkout", "task/P15-K07")
            _git(root, "merge", "--no-ff", "main", "-m", "[P15-K07] merge main")
            mod = _load(OUTER)
            merged, err = mod["history_state"](root)
            self.assertIsNone(err)
            self.assertEqual(merged, {"P15-K01", "P15-K02", "P15-K03", "P15-K07"})

    def test_run_judged_cases_are_not_in_the_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            cards = outer_cards()
            for c in cards:
                if c["id"] == "P15-L03":
                    c["cases"] = [{"name": "a", "where": "run:cargo test x"}]
            es = [entry("a", card="P15-L03")]
            root = outer_repo(tmp, es, cards, merged=["P15-L03"], branch="task/P15-L07")
            r = run_outer(root, "filter", "--on", "linux")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), "none()")

    def test_declared_test_target_name_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root, "Cargo.toml", '[workspace]\n')
            _write(root, "crates/a/Cargo.toml", '[package]\nname = "a"\n[[test]]\nname = "renamed"\npath = "tests/file.rs"\n')
            _write(root, "crates/a/tests/file.rs", "")
            _write(root, "crates/b/Cargo.toml", '[package]\nname = "b"\n')
            _write(root, "crates/b/tests/plain.rs", "")
            mod = _load(OUTER)
            self.assertIn("a::renamed", mod["_binary_candidates"](root, "crates/a/tests/file.rs"))
            self.assertIn("b::plain", mod["_binary_candidates"](root, "crates/b/tests/plain.rs"))

    def test_nightly_not_due_step_comes_before_the_gate(self):
        text = NIGHTLY.read_text(encoding="utf-8")
        self.assertLess(text.index("outer.py not-due checks"), text.index("outer.py gate (nightly)"))
        self.assertLess(text.index("keep full-suite junit"), text.index("outer.py not-due checks"))
        self.assertIn('--results "$RUNNER_TEMP/junit-nightly"', text)
        self.assertIn('junit-non-due.xml', text)


    def test_stale_results_are_not_written_under_this_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", by=["P15-L07"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"], branch="task/P15-L07")
            rel = make_red(root, "a", commit="0" * 40)
            r = run_outer(root, "gate", "--results", str(root / rel))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            written = json.loads((root / "target/outer/outer-results-linux.json").read_text(encoding="utf-8"))
            self.assertEqual(written.get("tests"), [])

    def test_nightly_total_counts_what_it_judges(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", on=["linux"], card="P15-L03"), entry("b", on=["nightly"], card="P15-L03"), entry("c", on=["macos"], card="P15-L03")]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"], branch="task/P15-L07")
            write_results(root, "target/outer/results-linux.json", results(root, [{"name": "b", "status": "passed", "output": ""}]))
            r = run_outer(root, "gate", "--on", "nightly", "--runner-os", "linux", "--results", str(root / "target/outer/results-linux.json"))
            self.assertIn("1 of 2 green", r.stdout + r.stderr)
            write_results(root, "target/outer/results-linux.json", results(root, [{"name": "a", "status": "passed", "output": ""}]))
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"))
            self.assertIn("1 of 1 green", r.stdout + r.stderr)

    def test_suite_command_in_a_comment_is_not_a_run(self):
        mod = _load(GATE)
        nightly = NIGHTLY.read_text(encoding="utf-8")
        release = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
        orig = mod["provenance_errors"](nightly, release)
        anchor = "      - name: doc tests"
        cmd = "cargo nextest run --workspace --all-targets --locked --no-tests=fail --profile ci --config-file x"
        cstep = f"      - name: fake\n        if: always()\n        run: echo '# {cmd}'\n"
        estep = f"      - name: fake\n        if: always()\n        run: echo \"{cmd}\"\n"
        rstep = f"      - name: fake\n        if: always()\n        run: {cmd}\n"
        self.assertEqual(mod["provenance_errors"](nightly.replace(anchor, cstep + anchor, 1), release), orig)
        self.assertEqual(mod["provenance_errors"](nightly.replace(anchor, estep + anchor, 1), release), orig)
        self.assertGreater(len(mod["provenance_errors"](nightly.replace(anchor, rstep + anchor, 1), release)), len(orig))


    def test_squashed_gate_record_is_accepted(self):
        mod = _load(PLAN)
        _orig_mc = mod["_main_ci_green"]
        mod["_main_ci_green"] = lambda root, card: True
        self.addCleanup(lambda: mod.__setitem__("_main_ci_green", _orig_mc))
        def make(root, stage, kind, binary=False):
            root.mkdir(parents=True, exist_ok=True)
            _git(root, "init", "-b", "main")
            rel = "docs/gates/" + stage + ".md"
            src = "crates/agent-cli/src/lib.rs"
            payload = b"\xff\xfe\x00" if binary else b"v1\n"
            (root / src).parent.mkdir(parents=True, exist_ok=True)
            (root / src).write_bytes(payload)
            _git(root, "add", ".")
            _git(root, "commit", "-m", "base")
            base = _git(root, "rev-parse", "HEAD").stdout.strip()
            _git(root, "checkout", "-b", "cand")
            newval = b"\xff\xfe\x01" if binary else b"v2\n"
            (root / src).write_bytes(newval)
            _git(root, "add", ".")
            _git(root, "commit", "-m", "candidate")
            cand = _git(root, "rev-parse", "HEAD").stdout.strip()
            if kind == "orphan":
                _git(root, "checkout", "--orphan", "orph")
                _git(root, "rm", "-rf", "--ignore-unmatch", ".")
                (root / src).parent.mkdir(parents=True, exist_ok=True)
                (root / src).write_bytes(newval)
                _git(root, "add", ".")
                _git(root, "commit", "-m", "candidate")
                cand = _git(root, "rev-parse", "HEAD").stdout.strip()
                _git(root, "checkout", "main")
            elif kind == "side":
                _git(root, "checkout", "main")
                _write(root, "side.txt", "x\n")
                _git(root, "add", ".")
                _git(root, "commit", "-m", "main moved")
            else:
                _git(root, "checkout", "main")
            (root / src).write_bytes(newval if kind not in ("side",) else b"different\n")
            _write(root, rel, f"Result: pass\nCommit: {cand}\n")
            _git(root, "add", ".")
            if kind == "ancestor":
                pass
            _git(root, "commit", "--allow-empty", "-m", "[P15-X01] gate")
            at = _git(root, "rev-parse", "HEAD").stdout.strip()
            _git(root, "update-ref", "refs/remotes/origin/main", at)
            card = {"id": "P15-X01", "stage": stage, "owns": [rel]}
            return mod["_gate_evidence_ok"](root, card)
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            for stage in ("1", "2A"):
                self.assertTrue(make(t / f"{stage}-squash", stage, "squash"), stage)
                self.assertTrue(make(t / f"{stage}-old", stage, "old"), stage)
                self.assertFalse(make(t / f"{stage}-side", stage, "side"), stage)
                self.assertFalse(make(t / f"{stage}-orphan", stage, "orphan"), stage)
                self.assertTrue(make(t / f"{stage}-bin", stage, "squash", binary=True), stage)


    def test_assert_with_a_message_is_an_assertion_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp); _git(root, "init", "-b", "main")
            _write(root, "src/lib.rs", 'fn a() {\n    assert!(ok, "说明");\n    assert!(\n        ok,\n        "多行");\n    debug_assert!(ok, "d");\n    assert_ne!(x, y, "n");\n}\n')
            _git(root, "add", "."); _git(root, "commit", "-m", "x")
            sha = _git(root, "rev-parse", "HEAD").stdout.strip()
            mod = _load(OUTER)
            for ln in (2, 3, 6, 7):
                out = f"panicked at src/lib.rs:{ln}:5:\n说明\n"
                got, why = mod["_proof_assertion_reason"](out, root, sha)
                self.assertTrue(got, (ln, why))

    def test_panic_that_says_assertion_is_not_an_assertion_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp); _git(root, "init", "-b", "main")
            _write(root, "src/lib.rs", 'fn a() {\n    panic!("assertion x");\n    unreachable!();\n    todo!();\n    x.expect("说明");\n    x.unwrap();\n}\n')
            _git(root, "add", "."); _git(root, "commit", "-m", "x")
            sha = _git(root, "rev-parse", "HEAD").stdout.strip()
            mod = _load(OUTER)
            for ln, col in ((2, 5), (3, 5), (4, 5), (5, 7), (6, 7)):
                out = f"panicked at src/lib.rs:{ln}:{col}:\nassertion x\n"
                got, why = mod["_proof_assertion_reason"](out, root, sha)
                self.assertEqual(got, "", (ln, why))
                self.assertTrue(why.startswith(("panic", "unreachable", "todo", "expect", "unwrap")), why)


    def test_assert_inside_a_helper_still_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp); _git(root, "init", "-b", "main")
            _write(root, "src/lib.rs", 'fn a() {\n    same_text(a, b);\n    check_all!(a, b);\n    same_text(&load().unwrap(), "x");\n}\n')
            _git(root, "add", "."); _git(root, "commit", "-m", "x")
            sha = _git(root, "rev-parse", "HEAD").stdout.strip(); mod = _load(OUTER)
            for ln in (2, 3, 4):
                got, why = mod["_proof_assertion_reason"](f"panicked at src/lib.rs:{ln}:5:\nassertion `left == right` failed\n", root, sha)
                self.assertTrue(got, (ln, why))

    def test_moved_lines_use_the_tree_that_ran(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("a", card="P15-X33", by=["P15-L07"])], outer_cards(), merged=[], branch="task/P15-X07")
            _write(root, "src/lib.rs", 'fn a() {\n    assert!(ok, "说明");\n}\n')
            _git(root, "add", "."); _git(root, "commit", "-m", "first")
            _write(root, "src/lib.rs", '\n\nfn a() {\n    assert!(ok, "说明");\n}\n')
            _git(root, "add", "."); _git(root, "commit", "-m", "moved")
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "failed", "output": "panicked at src/lib.rs:4:5:\n说明\n"}]))
            r = run_outer(root, "mine", "P15-X33", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('"a" waits for P15-L07', r.stdout + r.stderr)



    def test_mine_writing_accepts_assert_with_a_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            cards = outer_cards()
            root = outer_repo(tmp, [entry("a", card="P15-X33", by=["P15-L07"])], cards, merged=[], branch="task/P15-X07",
                              files={"src/lib.rs": 'fn a() {\n    assert!(ok, "说明");\n}\n',
                                     "src/panic.rs": 'fn b() {\n    panic!("assertion x");\n}\n'})
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "failed", "output": "panicked at src/lib.rs:2:5:\n说明\n"}]))
            r = run_outer(root, "mine", "P15-X33", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('"a" waits for P15-L07', r.stdout + r.stderr)
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "failed", "output": "panicked at src/panic.rs:2:5:\nassertion x\n"}]))
            r = run_outer(root, "mine", "P15-X33", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("panic", r.stdout + r.stderr)


    def test_mine_writing_still_red_after_its_card_merged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("a", card="P15-X33", by=["P15-L07"])], outer_cards(), merged=["P15-L07"], branch="task/P15-X07",
                              files={"src/lib.rs": 'fn a() {\n    assert!(ok, "说明");\n}\n'})
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "failed", "output": "panicked at src/lib.rs:2:5:\n说明\n"}]))
            r = run_outer(root, "mine", "P15-X33", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('"a" is red', r.stdout + r.stderr)


    def test_blocks_copy_allows_outer_by_cards_and_rejects_other_changes(self):
        import copy
        prop = json.loads((REPO / "docs/proposals/p15/blocks.json").read_text(encoding="utf-8"))
        task = json.loads((REPO / "docs/tasks/blocks.json").read_text(encoding="utf-8"))
        real_cards = {"P15-X33"}
        mod = _load(OUTER)
        self.assertEqual(mod["blocks_copy_errors"](prop, copy.deepcopy(task), real_cards), [])
        t2 = copy.deepcopy(task)
        t2["outer"][0]["by"].append("P15-X33")
        self.assertEqual(mod["blocks_copy_errors"](prop, t2, real_cards), [])
        t3 = copy.deepcopy(task)
        t3["outer"][0]["by"].append("P15-Z99")
        self.assertTrue(mod["blocks_copy_errors"](prop, t3, real_cards))
        t4 = copy.deepcopy(task)
        t4["blocks"][0]["name"] = "changed"
        self.assertTrue(mod["blocks_copy_errors"](prop, t4, real_cards))
        t5 = copy.deepcopy(task)
        t5["outer"] = t5["outer"][:-1]
        self.assertTrue(mod["blocks_copy_errors"](prop, t5, real_cards))
        t6 = copy.deepcopy(task)
        for a in t6["outer"]:
            if len(a.get("by") or []) >= 2:
                a["by"] = list(reversed(a["by"]))
                self.assertNotEqual(a["by"], next(x for x in task["outer"] if x.get("name") == a.get("name")).get("by"))
                self.assertTrue(mod["blocks_copy_errors"](prop, t6, real_cards))
                break


    def test_unknown_macro_ignores_printed_assertion_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp); _git(root, "init", "-b", "main")
            _write(root, "src/lib.rs", 'fn a() {\n    boom!("x");\n}\n')
            _git(root, "add", "."); _git(root, "commit", "-m", "x")
            sha = _git(root, "rev-parse", "HEAD").stdout.strip(); mod = _load(OUTER)
            got, why = mod["_proof_assertion_reason"]("checking assertion\npanicked at src/lib.rs:2:5:\nboom\n", root, sha)
            self.assertEqual(got, "")
            self.assertIn("boom", why)

    def test_proof_lookup_prefers_unknown_or_worst_status(self):
        mod = _load(OUTER)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            rows = [{"name": "a", "binary": "b", "status": "passed", "output": ""},
                    {"name": "a", "binary": "b", "status": "error", "output": ""}]
            row, amb = mod["_proof_lookup"](rows, "a", None, root)
            self.assertFalse(amb)
            self.assertEqual(row.get("status"), "error")


    def test_gate_export_is_not_passed_when_gate_rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", by=["P15-L07"]), entry("b", block="packs", card="P15-L07", by=["P15-L07"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"], branch="task/P15-L07")
            write_results(root, "target/outer/results-linux.json", results(root, [
                {"name": "a", "status": "passed", "output": ""}, {"name": "b", "status": "passed", "output": ""}]))
            seam_file(root, "a", ["want db.commit.after@run/wait_closed:1"])
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"), "--seam-log", str(root / "target/seam"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            data = json.loads((root / "target/outer/outer-results-linux.json").read_text(encoding="utf-8"))
            got = {t.get("name"): t.get("status") for t in data.get("tests") or []}
            self.assertEqual(len(data.get("tests") or []), 2, data)
            self.assertEqual(got.get("a"), "failed", data)
            self.assertEqual(got.get("b"), "passed", data)


    def test_cfg_test_strip_handles_strings_and_chars(self):
        mod = _load(OUTER)
        cases = [
            '#[cfg(test)]\nmod t { fn a() { let c = \'{\'; } }\nfn after() { stub!("P15-R12"); }\n',
            "#[cfg(test)]\nmod t { fn a() { let c = '\"'; } }\nfn after() { stub!(\"P15-R12\"); }\n",
            '#[cfg(test)]\nmod t { fn a() { let s = \"}\"; } }\nfn after() {}\n',
            '#[cfg(test)]\nmod t { fn a() { let s = r#\"{\"#; } }\nfn after() {}\n',
            '#[cfg(test)]\nmod t { fn a() { let s = br\"{\"; } }\nfn after() {}\n',
            '#[cfg(test)] use a::b;\nfn after() {}\n',
            '#[cfg(test)]\n// }\nmod t { }\nfn after() {}\n',
            '#[cfg(test)] mod t {}\nfn after() {}\n',
        ]
        for t in cases:
            for keep in (True, False):
                out = mod["_strip_code"](t, keep_strings=keep)
                self.assertIn("fn after", out, (keep, t, out))
                self.assertNotIn("mod t", out, (keep, t, out))


    def test_history_state_main_only_drops_branch_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"; root.mkdir(); _write(root, "docs/tasks/blocks.json", json.dumps({"outer": []}))
            _git(root, "init", "-b", "main"); _git(root, "add", "."); _git(root, "commit", "-m", "[P15-K01] main")
            _git(root, "update-ref", "refs/remotes/origin/main", "main"); _git(root, "checkout", "-b", "task/P15-K07")
            _git(root, "commit", "--allow-empty", "-m", "[P15-K07] work")
            mod = _load(OUTER)
            merged, _ = mod["history_state"](root, main_only=True)
            self.assertEqual(merged, {"P15-K01"})

    def test_directory_results_reject_stale_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", by=["P15-L07"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"], branch="task/P15-L07")
            make_red(root, "a", commit="0" * 40, system="linux")
            mod = _load(OUTER)
            data, err = mod["load_results"](root / "target/outer", root)
            self.assertIsNone(data)
            self.assertIn("results-linux.json", err or "")

    def test_real_registry_orders_same_stage_provider(self):
        mt = _load(PLAN)
        cards = {}
        for rel in (REPO / "docs/tasks").glob("*.json"):
            try:
                d = json.loads(rel.read_text(encoding="utf-8"))
            except ValueError:
                continue
            for t in d.get("tasks") or []:
                if isinstance(t, dict) and t.get("id"):
                    cards[t["id"]] = t
        reg = json.loads((REPO / "docs/tasks/blocks.json").read_text(encoding="utf-8"))
        deps = mt["registry_body_deps"](REPO, cards, mt["p15_deps"](cards, outer_entries=reg.get("outer")))
        self.assertIn("P15-X43", deps.get("P15-X36", []))

    def test_ci_notice_tells_authors_to_label_at_open(self):
        ci = (REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        lines = []
        for raw in ci.splitlines():
            if raw.lstrip().startswith("#"):
                continue
            lines.append(re.sub(r"\s+#.*$", "", raw))
        commands = "\n".join(lines)
        job = commands.split("\n  changes:", 1)[1].split("\n  test:", 1)[0]
        pattern = re.compile(
            r'sys\.exit\(0 if want else 1\).*?\bthen\b.*?'
            r'echo "os=true" >> "\$GITHUB_OUTPUT"\s*\n\s*exit 0\b',
            re.S)
        self.assertRegex(job, pattern)


    def test_main_ci_uses_commit_subject_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"; root.mkdir()
            _git(root, "init", "-b", "main")
            _write(root, "a.txt", "a\n"); _git(root, "add", "."); _git(root, "commit", "-m", "[P15-X06] gate")
            good = _git(root, "rev-parse", "HEAD").stdout.strip()
            _write(root, "b.txt", "b\n"); _git(root, "add", ".")
            _git(root, "commit", "-m", "[P15-A01] other", "-m", "body line\n[P15-X06] not a subject")
            _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
            _MODULES.pop(str(PLAN), None)
            mod = _load(PLAN)
            seen = []
            orig = mod["subprocess"]
            class Fake:
                class R:  # noqa: N801
                    returncode = 0; stdout = '[{"status":"completed","conclusion":"success"}]'; stderr = ""
                @staticmethod
                def run(args, **kw):
                    if args and args[0] == "gh":
                        seen.append(args[args.index("--commit") + 1])
                        return Fake.R()
                    return orig.run(args, **kw)
            mod["subprocess"] = Fake
            old_env = os.environ.get("GITHUB_REPOSITORY")
            os.environ["GITHUB_REPOSITORY"] = "o/r"
            try:
                ok = mod["_main_ci_green"](root, {"id": "P15-X06"})
            finally:
                mod["subprocess"] = orig
                if old_env is None:
                    os.environ.pop("GITHUB_REPOSITORY", None)
                else:
                    os.environ["GITHUB_REPOSITORY"] = old_env
            self.assertTrue(ok)
            self.assertEqual(seen, [good])


    def test_directory_unreadable_child_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            d = root / "res"; d.mkdir(); (d / "bad.xml").write_text("<not-xml", encoding="utf-8")
            mod = _load(OUTER)
            data, err = mod["load_results"](d, root)
            self.assertIsNone(data)
            self.assertIn("bad.xml", err or "")
            (d / "bad.xml").unlink(); (d / "bad.json").write_text("{broken", encoding="utf-8")
            data, err = mod["load_results"](d, root)
            self.assertIsNone(data)
            self.assertIn("bad.json", err or "")

    def test_seam_log_uses_result_binary_and_full_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            d = root / "seam"; d.mkdir()
            (d / "s__s.a.log").write_text("want db.commit.after@run/wait_closed:1\n", encoding="utf-8")
            (d / "other__other.a.log").write_text("want other.cut:x:1\n", encoding="utf-8")
            mod = _load(OUTER)
            text = mod["_read_seam_log"](d, "a", {"binary": "s", "name": "s::a"})
            self.assertIn("db.commit.after", text or "")
            self.assertNotIn("other.cut", text or "")

    def test_alias_import_call_target_resolves(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root, "crates/x/src/lib.rs", "use crate::budget::close as finish;\nfn a() { finish(); }\n")
            mod = _load(OUTER)
            calls = mod["_func_calls_and_marked"](root)
            self.assertIn(("crates/x/src/lib.rs", "budget::close"), [(c[0], c[1]) for c in calls])

    def test_python_lookup_disambiguates_by_card_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root, "tests/a.py", "def test_same():\n    pass\n")
            _write(root, "tools/tests/b.py", "def test_same():\n    pass\n")
            mod = _load(OUTER)
            got = mod["python_test_for"](root, "same", ["tools/tests/b.py"])
            self.assertTrue(str(got[0]).endswith("tools/tests/b.py"))

    def test_python_file_without_main_does_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            p = root / "t.py"
            p.write_text("import unittest\nprint('test_ghost ... ok')\nclass T(unittest.TestCase):\n    def test_ghost(self): pass\n", encoding="utf-8")
            mod = _load(OUTER)
            res, err = mod["run_python_test"](root, p, "T", "test_ghost", "linux")
            self.assertIsNone(err)
            self.assertEqual(res.get("status"), "error")

    def test_first_round_bad_tree_and_stale_breaks_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            cards = outer_cards() + [mkcard("P15-X09", kind="outer", cases=[mkcase("a", where="outer")])]
            root = outer_repo(tmp, [], cards, merged=[], branch="task/P15-X09")
            write_results(root, "target/tdd/first/junit.json", results(root, {"a": "passed"}))
            fp = root / "target/tdd/first/junit.json"
            d = json.loads(fp.read_text()); d["tree"] = "0" * 40; fp.write_text(json.dumps(d))
            r = run_outer(root, "proof", "--card", "P15-X09", "--first", "target/tdd/first")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("metadata", r.stdout + r.stderr)
            bp = root / "breaks.json"; bp.write_text(json.dumps({"head": "0" * 40, "results": []}))
            r = run_outer(root, "proof", "--card", "P15-X09", "--breaks", str(bp))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("another head", r.stdout + r.stderr)
            # bad first_sha expected commit
            write_results(root, "target/tdd/first/junit.json", results(root, {"a": "passed"}))
            r = run_outer(root, "proof", "--card", "P15-X09", "--first", "target/tdd/first",
                          env={"first_sha": "0" * 40})
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("first-round result", r.stdout + r.stderr)
            # break record commit mismatch
            head = _git(root, "rev-parse", "HEAD").stdout.strip()
            bp.write_text(json.dumps({"head": head, "results": [{"commit": "0" * 40, "status": "caught"}]}))
            r = run_outer(root, "proof", "--card", "P15-X09", "--breaks", str(bp))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("another commit", r.stdout + r.stderr)
            bp.write_text(json.dumps({"results": []}))
            r = run_outer(root, "proof", "--card", "P15-X09", "--breaks", str(bp))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("missing head", r.stdout + r.stderr)
            bp.write_text(json.dumps({"head": head, "results": [{"status": "caught"}]}))
            r = run_outer(root, "proof", "--card", "P15-X09", "--breaks", str(bp))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("missing commit", r.stdout + r.stderr)


    def test_empty_blocks_registry_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp); (root / "docs/tasks").mkdir(parents=True)
            mod = _load(PLAN)
            for body in ("{}", json.dumps({"outer": []})):
                (root / "docs/tasks/blocks.json").write_text(body)
                err = mod["load_blocks"](root)
                self.assertIn("_error", err or {}, body)

    def test_ci_doc_section_mentions_release_branch(self):
        doc = (REPO / "docs/04-spec/16-ci-and-gates.md").read_text(encoding="utf-8")
        sec = doc.split("## 1 CI", 1)[1].split("\n## ", 1)[0]
        self.assertIn("release/**", sec)


    def test_nightly_echo_guard_is_not_a_run(self):
        mod = _load(GATE)
        nightly = NIGHTLY.read_text(encoding="utf-8")
        release = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
        real = '          [ "${OA_SUITE_RED:-no}" = no ]'
        fake = '          echo \'[ "${OA_SUITE_RED:-no}" = no ]\''
        self.assertIn(real, nightly)
        orig = mod["provenance_errors"](nightly, release)
        bad = mod["provenance_errors"](nightly.replace(real, fake, 1), release)
        self.assertGreater(len(bad), len(orig))


    def test_nightly_guard_must_be_last_and_no_set_e(self):
        mod = _load(GATE)
        nightly = NIGHTLY.read_text(encoding="utf-8")
        release = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
        real = '          [ "${OA_SUITE_RED:-no}" = no ]'
        self.assertIn(real, nightly)
        orig = mod["provenance_errors"](nightly, release)
        trailing = nightly.replace(real, real + '\n          echo after', 1)
        self.assertGreater(len(mod["provenance_errors"](trailing, release)), len(orig))
        set_e = nightly.replace(real, '          set +e\n' + real, 1)
        self.assertGreater(len(mod["provenance_errors"](set_e, release)), len(orig))
        commented = nightly.replace(real, real + ' # propagate full suite failure', 1)
        self.assertEqual(len(mod["provenance_errors"](commented, release)), len(orig))


    def test_nightly_guard_bypasses_are_rejected(self):
        mod = _load(GATE)
        nightly = NIGHTLY.read_text(encoding="utf-8")
        release = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
        real = '          [ "${OA_SUITE_RED:-no}" = no ]'
        self.assertIn(real, nightly)
        orig = mod["provenance_errors"](nightly, release)
        bad_lines = [
            "          echo '[ \"${OA_SUITE_RED:-no}\" = no ]'",
            "          printf %s '[ \"${OA_SUITE_RED:-no}\" = no ]'",
            "          true || [ \"${OA_SUITE_RED:-no}\" = no ]",
            "          false && [ \"${OA_SUITE_RED:-no}\" = no ]",
            "          ! [ \"${OA_SUITE_RED:-no}\" = no ]",
            "          : [ \"${OA_SUITE_RED:-no}\" = no ]",
            "          exit 0\n" + real,
            "          trap 'exit 0' EXIT\n" + real,
            "          OA_SUITE_RED=no\n" + real,
            "          echo `\n" + real,
        ]
        for bad_line in bad_lines:
            text = nightly.replace(real, bad_line, 1)
            self.assertNotEqual(text, nightly, bad_line)
            self.assertGreater(len(mod["provenance_errors"](text, release)), len(orig), bad_line)
        commented = nightly.replace(real, real + ' # propagate full suite failure', 1)
        self.assertEqual(len(mod["provenance_errors"](commented, release)), len(orig))


    def test_nightly_gate_command_bypasses_rejected(self):
        mod = _load(GATE)
        nightly = NIGHTLY.read_text(encoding="utf-8")
        release = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
        orig = mod["provenance_errors"](nightly, release)
        cmd = '          python3 -I tools/outer.py gate --on nightly --runner-os "$sys" --results "$RUNNER_TEMP/junit-nightly" --seam-log "$OA_SEAM_LOG"'
        variants = [
            nightly.replace(cmd, cmd + ' || true', 1),
            nightly.replace(cmd, cmd + ' &', 1),
            nightly.replace(cmd, "          echo " + cmd.strip(), 1),
            nightly.replace(cmd + '\n', '', 1),
            nightly.replace(cmd, cmd.replace('--on nightly', '--on pr'), 1),
            nightly.replace('      - name: outer.py gate (nightly)\n        run:', '      - name: outer.py gate (nightly)\n        continue-on-error: true\n        run:', 1),
        ]
        for text in variants:
            self.assertNotEqual(text, nightly)
            self.assertGreater(len(mod["provenance_errors"](text, release)), len(orig))


    def test_nightly_suite_failure_and_defaults_shell_checked(self):
        mod = _load(GATE)
        nightly = NIGHTLY.read_text(encoding="utf-8")
        release = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")
        orig = mod["provenance_errors"](nightly, release)
        suite = '|| echo "OA_SUITE_RED=yes" >> "$GITHUB_ENV"'
        dropped = nightly.replace(' ' + suite, '', 1).replace(
            '      - name: three-system full suite\n        run:',
            '      - name: three-system full suite\n        continue-on-error: true\n        run:', 1)
        self.assertNotEqual(dropped, nightly)
        self.assertGreater(len(mod["provenance_errors"](dropped, release)), len(orig))
        shell = nightly.replace('defaults:\n  run:\n    shell: bash', 'defaults:\n  run:\n    shell: bash {0}', 1)
        self.assertNotEqual(shell, nightly)
        self.assertGreater(len(mod["provenance_errors"](shell, release)), len(orig))
        job_coe = nightly.replace('  explore:\n', '  explore:\n    continue-on-error: true\n', 1)
        self.assertNotEqual(job_coe, nightly)
        self.assertGreater(len(mod["provenance_errors"](job_coe, release)), len(orig))


    def test_batch_real_state_reads_batch_evidence(self):
        mod = _load(OUTER)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp); d = root / "target/gate/2A"; d.mkdir(parents=True)
            c, o = "a" * 40, "b" * 40
            def rows(name, items):
                (d / name).write_text("\n".join(json.dumps(x) for x in items) + "\n", encoding="utf-8")
            rows("real.jsonl", [{"commit": c, "case": "x", "result": "pass"}])
            self.assertEqual(mod["batch_real_state"](root, "2A", c, "x"), "pass")
            rows("real.json", [{"commit": c, "name": "x", "result": "fail"}])
            self.assertEqual(mod["batch_real_state"](root, "2A", c, "x"), "fail")
            (d / "real.json").unlink()
            rows("real.jsonl", [{"commit": c, "case": "x", "result": "not run"}])
            self.assertEqual(mod["batch_real_state"](root, "2A", c, "x"), "not_run")
            rows("real.jsonl", [{"commit": o, "case": "x", "result": "pass"}])
            self.assertIsNone(mod["batch_real_state"](root, "2A", c, "x"))
            rows("real.jsonl", [{"commit": c, "case": "x", "result": "pass"}, {"commit": c, "case": "x", "result": "fail"}])
            self.assertEqual(mod["batch_real_state"](root, "2A", c, "x"), "fail")
            rows("real.jsonl", [{"commit": c, "result": "pass"}])
            self.assertIsNone(mod["batch_real_state"](root, "2A", c, "x"))
            (d / "real.jsonl").unlink()
            (d / "real.json").write_text('{"commit": "' + c + '", "case": "x", "result": "pass"}\n{"commit": "' + c + '", "case": "x", "result": "fail"', encoding="utf-8")
            self.assertIsNone(mod["batch_real_state"](root, "2A", c, "x"))
            (d / "real.json").write_text('{"commit": "' + c + '", "case": "x", "result": "pass"}}\n', encoding="utf-8")
            self.assertIsNone(mod["batch_real_state"](root, "2A", c, "x"))
            rows("real.json", [{"commit": c, "case": "x", "result": "pass"}])
            self.assertEqual(mod["batch_real_state"](root, "2A", c, "x"), "pass")


    def test_jobs_push_requires_ref_and_release_ref_skips_block_status(self):
        mod = _load(GATE)
        ci = (REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        table = mod["route_table"](ci, "push", False, {}, ref="refs/heads/release/1.0")
        self.assertFalse(table["block-status"]["runs"])
        self.assertTrue(mod["route_table"](ci, "push", False, {}, ref="refs/heads/main")["block-status"]["runs"])
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            (d / "results.json").write_text(json.dumps({"sha": "a" * 40, "jobs": {}}), encoding="utf-8")
            env = dict(os.environ); env.pop("GITHUB_REF", None)
            r = subprocess.run([sys.executable, "-I", str(GATE), "jobs", "--ci", str(REPO / ".github/workflows/ci.yml"),
                                "--event", "push", "--os", "false", "--sha", "a" * 40, "--results", str(d / "results.json")],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("推送要写 --ref", r.stdout + r.stderr)
            sha = "a" * 40
            def build(ref):
                t = mod["route_table"](ci, "push", False, {}, ref=ref)
                jobs = {}
                for name, info in t.items():
                    ok = info["runs"]
                    skipped = (name == "block-status") or not ok
                    jobs[name] = {"sha": sha, "run_attempt": 1, "conclusion": "skipped" if skipped else "success", "tests": [], "skipped_lines": []}
                return {"sha": sha, "run_attempt": 1, "jobs": jobs}
            self.assertEqual(mod["check_jobs_run"](ci, "push", False, sha, build("refs/heads/release/1.0"), [], ref="refs/heads/release/1.0"), [])
            errs = mod["check_jobs_run"](ci, "push", False, sha, build("refs/heads/main"), [], ref="refs/heads/main")
            self.assertIn("block-status: 条件误跳", errs)

    def test_batch_real_evidence_drives_gate_stage(self):
        tc = _load(TOOLS / "tests" / "test_checks.py")
        h = object.__new__(tc["X56BatchGateChecks"])
        def run2(rows, readme=None):
            with tempfile.TemporaryDirectory() as tmp:
                info = h._build_raw_stage(tmp, "1")
                root, sd, sha = info["root"], info["stage_dir"], info["sha"]
                (root / "tools").mkdir(parents=True, exist_ok=True)
                (root / "tools/outer.py").write_text((TOOLS / "outer.py").read_text(encoding="utf-8"), encoding="utf-8")
                (root / "docs/tasks/_p15-scenes.json").write_text(json.dumps({"scenes": [
                    {"id": "R1", "batch": "1", "cases": ["P15-X99/one_real"]}]}), encoding="utf-8")
                fp = root / "docs/tasks/p15-1-cross.json"
                doc = {"tasks": []}
                if fp.is_file():
                    doc = json.loads(fp.read_text(encoding="utf-8"))
                doc.setdefault("tasks", []).append({"id": "P15-X99", "stage": "1", "cases": [{"name": "one_real", "where": "batch:1", "os": ["linux", "macos", "windows"]}]})
                fp.write_text(json.dumps(doc), encoding="utf-8")
                if readme is not None:
                    (root / "README.md").write_text(readme, encoding="utf-8")
                (sd / "real.jsonl").write_text("\n".join(json.dumps(dict(x, commit=sha) if x.get("commit") == "C" else x) for x in rows) + "\n", encoding="utf-8")
                h._refresh_raw_artifacts(info)
                proc = h._run_stage(info, "1")
                return proc.returncode, h._out(proc)
        rc, out = run2([{"commit": "C", "case": "one_real", "result": "pass"}])
        self.assertEqual(rc, 0, out)
        rc, out = run2([{"commit": "C", "case": "one_real", "result": "fail"}])
        self.assertEqual(rc, 1, out)
        rc, out = run2([{"commit": "C", "case": "one_real", "result": "not run"}], "Not checked with real models: one_real\n")
        self.assertEqual(rc, 0, out)
        rc, out = run2([{"commit": "C", "case": "one_real", "result": "not run"}])
        self.assertEqual(rc, 1, out); self.assertIn("not disclosed in README", out)
        rc, out = run2([{"commit": "OTHER", "case": "one_real", "result": "pass"}])
        self.assertEqual(rc, 1, out); self.assertIn("not disclosed in README", out)
        rc, out = run2([{"commit": "C", "case": "one_real", "result": "pass"}, {"commit": "C", "case": "one_real", "result": "fail"}])
        self.assertEqual(rc, 1, out)
        rc, out = run2([{"commit": "C", "result": "pass"}])
        self.assertEqual(rc, 1, out); self.assertIn("not disclosed in README", out)
        rc, out = run2([{"commit": "C", "case": "one_real", "result": "pass", "runs": ["pass", "not run"]}])
        self.assertNotEqual(rc, 0, out)


    def test_async_cross_needs_caller_marker_run(self):
        mod = _load(OUTER); h = OuterCrossCases20To30("test_own_tests_do_not_count_as_a_crossing")
        P = "fn x() { budget::close(1).await; }\n"
        M = 'pub async fn end() {\n    mark!("db::end", ?);\n    budget::close(1).await;\n}\n'
        def go(seam, caller, want):
            with tempfile.TemporaryDirectory() as tmp:
                src = {"crates/agent-runner/src/db/end.rs": caller,
                       "crates/agent-runner/src/budget/close.rs": 'pub async fn close(n: i32) {\n    mark!("budget::close", ?);\n    let _ = n;\n}\n'}
                cards = outer_cards() + [mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/end.rs"]),
                                          mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/close.rs"])]
                root = h.scan_repo(tmp, src, entries=[entry("a", card="P15-X07", by=["P15-R01", "P15-L03"])],
                                   cards=cards, merged=["P15-R01", "P15-L03", "P15-X07"])
                write_results(root, "target/outer/results-linux.json", results(root, [{"name": "a", "status": "passed", "output": ""}]))
                seam_file(root, "a", seam)
                r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"), "--seam-log", str(root / "target/seam"))
                self.assertEqual(r.returncode == 0, want, r.stdout + r.stderr)
                if not want and "replaced" not in (r.stdout + r.stderr):
                    self.assertIn("加 mark!", r.stdout + r.stderr)
        go(["fn budget::close real ?"] * 3, P, False)
        go(["fn budget::close real ?"], M, False)
        go(["fn db::end real ?", "fn budget::close real ?"], M, True)
        go(["fn db::end fake", "fn budget::close real ?"], M, False)

    def test_stub_other_spellings_are_red(self):
        mod = _load(OUTER)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root, "crates/a/src/bad.rs", 'fn a() { stub!(r#"P15-R12"#); stub!["P15-R12"]; stub!(); }\n')
            cards = {"P15-R12": mkcard("P15-R12", stage="1", owns=["crates/a/src/bad.rs"])}
            errs = mod["scan_errors"](root, {"outer": []}, cards, set())[0]
            self.assertGreaterEqual(len([e for e in errs if "crates/a/src/bad.rs:1:" in e and "no such card" in e]), 3, errs)

    def test_pytest_parameterized_and_kinds(self):
        mod = _load(OUTER); orig = mod["python_cmd"]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            p = root / "t.py"; p.write_text("def test_many(x): pass\n", encoding="utf-8")
            cases = [
                ("6 passed", [sys.executable, "-I", "-c", "print('====== 6 passed in 0.01s ======')"], "passed"),
                ("warning", [sys.executable, "-I", "-c", "print('====== 1 passed, 1 warning in 0.01s ======')"], "passed"),
                ("skipped", [sys.executable, "-I", "-c", "print('====== 1 passed, 1 skipped in 0.01s ======')"], "error"),
                ("xfailed", [sys.executable, "-I", "-c", "print('====== 1 passed, 1 xfailed in 0.01s ======')"], "error"),
                ("xpassed", [sys.executable, "-I", "-c", "print('====== 1 passed, 1 xpassed in 0.01s ======')"], "error"),
                ("failed", [sys.executable, "-I", "-c", "print('====== 1 failed in 0.01s ======'); raise SystemExit(1)"], "failed"),
            ]
            try:
                for label, cmd, status in cases:
                    mod["python_cmd"] = lambda *a, _cmd=cmd: _cmd
                    res, _ = mod["run_python_test"](root, p, None, "test_many", "linux")
                    self.assertEqual(res["status"], status, label + ": " + res.get("output", ""))
            finally:
                mod["python_cmd"] = orig


    def test_uncovered_cross_marks_export_and_report_red(self):
        mod = _load(OUTER)
        with tempfile.TemporaryDirectory() as tmp:
            h = OuterCrossCases20To30("test_own_tests_do_not_count_as_a_crossing")
            src = {"crates/agent-runner/src/db/end.rs": "fn x() { budget::close(1); }\n",
                   "crates/agent-runner/src/budget/close.rs": 'pub fn close(n: i32) {\n    mark!("budget::close");\n    let _ = n;\n}\n'}
            cards = outer_cards() + [mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/end.rs"]),
                                      mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/close.rs"])]
            root = h.scan_repo(tmp, src, entries=[entry("a", card="P15-X07", by=["P15-R01", "P15-L03"])],
                               cards=cards, merged=["P15-R01", "P15-L03", "P15-X07"])
            write_results(root, "target/outer/results-linux.json", results(root, [{"name": "a", "status": "passed", "output": ""}]))
            seam_file(root, "a", ["fn budget::close real crates/agent-runner/src/budget/close.rs:2"] * 30)
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"), "--seam-log", str(root / "target/seam"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertNotIn("加 mark!", r.stdout + r.stderr)
            export = root / "target/outer/outer-results-linux.json"
            data = json.loads(export.read_text(encoding="utf-8"))
            arows = [t for t in data.get("tests") or [] if t.get("name") == "a"]
            self.assertEqual(len(arows), 1, data)
            self.assertEqual(arows[0].get("status"), "failed", data)
            rpt = run_outer(root, "report", "--dry-run", "--results", str(export))
            rout = rpt.stdout + rpt.stderr
            self.assertIn("block/books-1 pending", rout)
            self.assertNotIn("block/books-1 success", rout)


    def test_python_execution_status_table(self):
        g = _load(OUTER)
        class R:
            def __init__(self, rc, out="", err=""):
                self.returncode, self.stdout, self.stderr = rc, out, err
        ut_pass = R(0, "", "Ran 1 test in 0.000s\n\nOK\n")
        ut_fail = R(1, "", "FAIL: test_a\nAssertionError\nRan 1 test in 0.000s\n\nFAILED (failures=1)\n")
        ut_err = R(1, "", "ERROR: test_a\nValueError\nRan 1 test in 0.000s\n\nFAILED (errors=1)\n")
        ut_skip = R(0, "test_a ... skipped 'no'\n", "Ran 1 test in 0.000s\n\nOK (skipped=1)\n")
        ut_loader = R(1, "", "test_a (unittest.loader._FailedTest.test_a) ... ERROR\nRan 1 test in 0.000s\n\nFAILED (errors=1)\n")
        ut_zero = R(1, "", "ImportError: no module\nRan 0 tests in 0.000s\n\nFAILED (errors=1)\n")
        ut_syntax = R(1, "", "SyntaxError: invalid syntax\n")
        ut_ghost = R(0, "test_ghost ... ok\n", "")
        py_pass = R(0, "1 passed in 0.01s\n", "")
        py_param = R(0, "2 passed in 0.02s\n", "")
        py_warn = R(0, "1 passed, 1 warning in 0.01s\n", "")
        py_fail = R(1, "FAILED tests/a.py::test_a\n1 failed in 0.04s\n", "")
        py_skip = R(4, "1 skipped in 0.01s\n", "")
        py_skip_mixed = R(1, "1 passed, 1 skipped in 0.03s\n", "")
        py_red_skip = R(1, "1 passed, 1 failed, 1 skipped in 0.03s\n", "")
        py_xfail = R(0, "1 xfailed in 0.02s\n", "")
        py_xpass = R(0, "1 xpassed in 0.02s\n", "")
        py_err = R(2, "ERROR collecting tests/a.py\n1 error in 0.03s\n", "")
        py_none = R(5, "no tests ran in 0.01s\n", "")
        cases = [(ut_pass, "T", "passed"), (ut_fail, "T", "failed"), (ut_err, "T", "failed"),
                 (ut_skip, "T", "error"), (ut_loader, "T", "error"), (ut_zero, "T", "error"),
                 (ut_syntax, "T", "error"), (ut_ghost, "T", "error"), (py_pass, None, "passed"),
                 (py_param, None, "passed"), (py_warn, None, "passed"), (py_fail, None, "failed"),
                 (py_skip, None, "error"), (py_skip_mixed, None, "error"), (py_red_skip, None, "failed"),
                 (py_xfail, None, "error"), (py_xpass, None, "error"),
                 (py_err, None, "error"), (py_none, None, "error")]
        real_run = g["subprocess"].run
        with tempfile.TemporaryDirectory() as tmp:
            tp, pp = pathlib.Path(tmp) / "t.py", pathlib.Path(tmp) / "p.py"
            tp.write_text("import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n", encoding="utf-8")
            pp.write_text("def test_a():\n    pass\n", encoding="utf-8")
            try:
                for res, cls, want in cases:
                    g["subprocess"].run = lambda *a, res=res, **k: res
                    got, err = g["run_python_test"](pathlib.Path(tmp), tp if cls else pp, cls, "test_a", "linux")
                    self.assertIsNone(err)
                    self.assertEqual(got.get("status"), want, res.__dict__)
            finally:
                g["subprocess"].run = real_run

    def test_first_round_log_reads_skipped_forms(self):
        read = outer_mod()["_python_log_results"]
        lines = ["SKIPPED tests/test_x.py::test_a", "XFAIL tests/test_x.py::test_b", "XPASS tests/test_x.py::test_c",
                 "tests/test_x.py::test_d SKIPPED", "test_e (m.T.test_e) ... skipped 'no'",
                 "test_f (m.T.test_f) ... expected failure", "test_g (m.T.test_g) ... unexpected success"]
        with tempfile.TemporaryDirectory() as tmp:
            p = write(tmp, "round.log", "\n".join(lines) + "\n")
            got = read(p.parent)
            for n in "abcdefg":
                self.assertIn(n, got, n)
                self.assertEqual(got[n][0][0], "skipped", (n, got[n]))

    def test_method_calls_cross_or_are_named_ambiguous(self):
        mod = outer_mod()
        def run(files):
            with tempfile.TemporaryDirectory() as tmp:
                root = outer_repo(tmp, [], outer_cards(), files=files)
                return mod["compute_cross"](root, mod["load_registry"](root), mod["load_cards"](root), set())
        probe = "crates/agent-runner/src/budget/probe.rs"
        frame = "crates/agent-runner/src/verify/frame.rs"
        target = 'impl EnvProbe { pub fn refresh(&self) { mark!("EnvProbe::refresh"); } }\n'
        other = 'impl Other { pub fn refresh(&self) { mark!("Other::refresh"); } }\n'
        unc, amb = run({probe: target, frame: "fn f(w: EnvProbe) { w.refresh(); }\n"})[:2]
        self.assertIn("EnvProbe::refresh", [t for _, t in unc])
        unc, amb = run({probe: target, frame: "fn f(w: &EnvProbe) { EnvProbe::refresh(w); }\n"})[:2]
        self.assertIn("EnvProbe::refresh", [t for _, t in unc])
        unc, amb = run({probe: target, frame: "fn f(w: Waits) { w.refresh(); }\n"})[:2]
        self.assertIn("EnvProbe::refresh", [t for _, t in unc])
        unc, amb = run({probe: target, "crates/agent-runner/src/budget/other.rs": other,
                        frame: "fn f(w: EnvProbe) { w.refresh(); }\n"})[:2]
        self.assertIn("EnvProbe::refresh", [t for _, t in unc])
        self.assertTrue(any("Other::refresh" in a for a in amb), amb)
        unc, amb = run({probe: target, "crates/agent-runner/src/budget/other.rs": other,
                        frame: "fn f(w: Unknown) { w.refresh(); }\n"})[:2]
        self.assertEqual([t for _, t in unc], [])
        self.assertEqual(len(amb), 2, amb)
        own = 'impl EnvProbe { pub fn refresh(&self) { mark!("EnvProbe::refresh"); self.refresh(); } }\n'
        unc, amb = run({probe: own, "crates/agent-runner/src/budget/other.rs": other})[:2]
        self.assertNotIn("EnvProbe::refresh", [t for _, t in unc])
        unc, amb = run({probe: target, "crates/agent-runner/src/budget/call.rs": "fn f(w: EnvProbe) { w.refresh(); }\n"})[:2]
        self.assertEqual([t for _, t in unc], [])
        unc, amb = run({probe: target, frame: "fn g(w: EnvProbe) { w.refresh(); }\n",
                        "crates/agent-runner/src/db/other.rs": "fn f(w: EnvProbe) { w.refresh(); }\n"})[:2]
        self.assertEqual([t for _, t in unc].count("EnvProbe::refresh"), 2, unc)

    def test_short_mark_reports_full_name(self):
        h = OuterCrossCases20To30("test_own_tests_do_not_count_as_a_crossing")
        with tempfile.TemporaryDirectory() as tmp:
            src = {"crates/agent-runner/src/db/end.rs": "fn x() { budget::close(1); }\n",
                   "crates/agent-runner/src/budget/mod.rs": 'pub fn close() { mark!("close"); }\n'}
            cards = outer_cards() + [mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/end.rs"]),
                                      mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/mod.rs"])]
            root = h.scan_repo(tmp, src, entries=[entry("a", card="P15-X07", by=["P15-R01", "P15-L03"])],
                               cards=cards, merged=["P15-R01", "P15-L03", "P15-X07"])
            write_results(root, "target/outer/results-linux.json", results(root, [{"name": "a", "status": "passed", "output": ""}]))
            seam_file(root, "a", ["fn budget::close real crates/agent-runner/src/budget/mod.rs:2"] * 30)
            r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"), "--seam-log", str(root / "target/seam"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('记号要写全：mark!("budget::close")', r.stdout + r.stderr)

    def test_waiting_check_unrun_results_are_red(self):
        g = _load(OUTER); h = OuterCrossCases20To30("test_own_tests_do_not_count_as_a_crossing")
        def go(rows, want, body=False, py=None, msg=None):
            with tempfile.TemporaryDirectory() as tmp:
                cards = outer_cards() + [mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/end.rs"]),
                                          mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/close.rs"])]
                src = {"crates/agent-runner/src/db/end.rs": "fn x() {}\n",
                       "crates/agent-runner/src/budget/close.rs": "pub fn close(n: i32) { let _ = n; }\n"}
                root = h.scan_repo(tmp, src, entries=[entry("a", card="P15-X07", by=["P15-R01", "P15-L03"])],
                                   cards=cards, merged=["P15-R01", "P15-X07"])
                write_results(root, "target/outer/results-linux.json", results(root, rows))
                seam_file(root, "a", [])
                if body:
                    (root / "crates/agent-runner/tests").mkdir(parents=True, exist_ok=True)
                    (root / "crates/agent-runner/tests/a.rs").write_text("#[test]\nfn a() { assert!(false); }\n", encoding="utf-8")
                if py is not None:
                    (root / "tests").mkdir(parents=True, exist_ok=True)
                    (root / "tests/a.py").write_text(py, encoding="utf-8")
                r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"), "--seam-log", str(root / "target/seam"))
                out = r.stdout + r.stderr
                self.assertEqual(r.returncode == 0, want, out)
                if msg:
                    self.assertIn(msg, out)
                    self.assertNotIn("no test named", out)
        go([{"name": "a", "status": "failed", "output": "panicked at crates/x.rs: not yet: P15-L03"}], True)
        go([{"name": "a", "status": "failed", "output": "assertion `left == right` failed", "assertion": True}], True)
        go([{"name": "a", "status": "failed", "output": 'assertion failed: left: "skipped"'}], True)
        go([], False)
        go([{"name": "a", "status": "timeout", "output": ""}], False)
        go([{"name": "a", "status": "passed", "output": "skipped: no docker"}], False)
        go([{"name": "b", "status": "passed", "output": ""}], False, True)
        red_py = 'import unittest\nclass T(unittest.TestCase):\n    def test_a(self): self.assertEqual(1, 2)\nif __name__ == "__main__": unittest.main()\n'
        go([{"name": "b", "status": "passed", "output": ""}], True, py=red_py)
        skip_py = 'import unittest\nclass T(unittest.TestCase):\n    @unittest.skip("no")\n    def test_a(self): self.assertEqual(1, 1)\nif __name__ == "__main__": unittest.main()\n'
        go([{"name": "b", "status": "passed", "output": ""}], False, py=skip_py)
        go([{"name": "b", "status": "passed", "output": ""}], False, py='import missing_module\ndef test_a(): assert False\n', msg='"a" did not run')

class SelfCheckL1(unittest.TestCase):
    def _root(self, tmp, *, kind="outer", files=None):
        card = mkcard("P15-X33", kind=kind, cases=[mkcase("a", where="outer")],
                      tests=["tests/scenarios/tests/outer_x33.rs"])
        cards = [c if c["id"] != "P15-X33" else card for c in outer_cards()]
        return outer_repo(tmp, [entry("a", card="P15-X33", by=[])], cards, merged=["P15-X33"],
                          branch="task/P15-X33", files=files)

    def test_passing_unittest_log_text_is_still_passed(self):
        m = outer_mod()
        case = ("import unittest\nclass T(unittest.TestCase):\n    def test_x(self):\n"
                "        print(%r)\n        self.assertTrue(True)\n"
                "if __name__ == '__main__': unittest.main()\n")
        with tempfile.TemporaryDirectory() as tmp:
            for i, text in enumerate(("1 failed attempt recovered", "2 skipped files",
                                      "1 failed in 0.01s", "1 skipped in 0.01s")):
                p = pathlib.Path(tmp) / f"t{i}.py"
                p.write_text(case % text, encoding="utf-8")
                res, _ = m["run_python_test"](pathlib.Path(tmp), p, "T", "test_x", "linux", name="x")
                self.assertEqual(res["status"], "passed", (text, res))

    def test_assertion_with_error_log_is_red(self):
        m = outer_mod()
        for out in ("ERROR: log\nFAIL: test_a (m.T.test_a)\nAssertionError: 1 != 2\n",
                    "ERROR: log\nFAILED tests/x.py::test_a - AssertionError: assert 1 == 2\n"):
            self.assertEqual(m["classify_result"]({"name": "a", "status": "failed", "output": out}, "a")["state"],
                             "red", out)
            self.assertTrue(m["red_reason"](pathlib.Path("."), {"name": "a", "card": "P15-X33", "by": []},
                                            {"output": out}, "P15-X33", set(), {"P15-X33": {"id": "P15-X33"}})[0], out)
        rust = "ERROR: the fake server said no\nthread 'a' panicked at crates/a/tests/b.rs:3:5:\n"
        rust += "assertion `left == right` failed\n"
        self.assertTrue(m["_proof_assertion_reason"](rust)[0])

    def test_printed_skip_lines_never_pass(self):
        m = outer_mod()
        skips = ("skipped: no docker here\n", "test_a (m.T.test_a) ... skipped 'no docker'\n",
                 "tests/x.py::test_a SKIPPED\n", "SKIPPED tests/x.py::test_a\n",
                 "test_a (m.T.test_a) ... expected failure\n",
                 "1 skipped in 0.01s\n", "1 xfailed in 0.01s\n")
        for line in skips:
            self.assertFalse(m["passed"]({"status": "passed", "output": line}), line)
        self.assertTrue(m["passed"]({"status": "passed", "output": 'assertion failed: left: "skipped"\n'}))
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "python.log", "test_a (m.T.test_a) ...\nskipped: no docker here\nok\n")
            got = m["_python_log_results"](pathlib.Path(tmp)).get("a", [])
            self.assertEqual([x[0] for x in got], ["skipped"], got)

    def test_mine_passed_with_unittest_skip_line_is_did_not_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp, files={"tests/scenarios/Cargo.toml": '[package]\nname = "scenarios"\n',
                                           "tests/scenarios/tests/outer_x33.rs": "#[test]\nfn a(){}\n"})
            write_results(root, "target/outer/skip.json", results(root, [
                {"name": "a", "binary": "scenarios::outer_x33", "status": "passed",
                 "output": "test_a (m.T.test_a) ... skipped 'no docker'\n"}]))
            r = run_outer(root, "mine", "P15-X33", "--results", str(root / "target/outer/skip.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('"a" did not run', r.stdout + r.stderr)

    def test_cmd_proof_only_failed_status_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp, files={"tests/scenarios/Cargo.toml": '[package]\nname = "scenarios"\n',
                                           "tests/scenarios/tests/outer_x33.rs": "#[test]\nfn a(){}\n"})
            rows = (
                ({"name": "a", "binary": "scenarios::outer_x33", "status": "ignored",
                  "output": "AssertionError: x\n"}, "skipped", ""),
                ({"name": "a", "binary": "scenarios::outer_x33", "status": "error",
                  "output": "FAIL: test_a\nAssertionError: x\n"}, "skipped", ""),
                ({"name": "a", "binary": "scenarios::outer_x33", "status": "passed",
                  "output": "skipped: no docker here\n"}, "skipped", ""),
                ({"name": "a", "binary": "scenarios::outer_x33", "status": "failed",
                  "output": "ERROR: log\nFAIL: test_a (m.T.test_a)\nAssertionError: 1 != 2\n"},
                 "failed", "FAIL: test_a (m.T.test_a)"),
            )
            for row, status, assertion in rows:
                write_results(root, "target/tdd/first/junit.json", results(root, [row]))
                r = run_outer(root, "proof", "--card", "P15-X33", "--first", "target/tdd/first")
                got = json.loads((root / "target/tdd/proof.json").read_text(encoding="utf-8"))["cases"]["a"]
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(got["status"], status, (row, got))
                self.assertEqual(got["assertion"], assertion, (row, got))

    def test_mine_bad_results_file_reports_unreadable(self):
        py = ("import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n"
              "if __name__ == '__main__': unittest.main()\n")
        with tempfile.TemporaryDirectory() as tmp:
            card = mkcard("P15-X33", kind="outer", cases=[mkcase("a", where="test:tools/tests/outer_y.py")],
                          tests=["tools/tests/outer_y.py"])
            cards = [c if c["id"] != "P15-X33" else card for c in outer_cards()]
            root = outer_repo(tmp, [entry("a", card="P15-X33", by=[])], cards, merged=["P15-X33"],
                              branch="task/P15-X33", files={"tools/tests/outer_y.py": py})
            write(root, "target/outer/results-linux.json", "{broken")
            r = run_outer(root, "mine", "P15-X33")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("unreadable results file", r.stdout + r.stderr)
            r = run_outer(root, "mine", "P15-X33", "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("unreadable results file", r.stdout + r.stderr)
            (root / "target/outer/results-linux.json").unlink()
            r = run_outer(root, "mine", "P15-X33")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_unittest_expected_failure_summaries_are_error(self):
        m = outer_mod()
        body = "import unittest\nclass T(unittest.TestCase):\n    @unittest.expectedFailure\n    def test_x(self):\n        {}\nif __name__ == '__main__': unittest.main()\n"
        with tempfile.TemporaryDirectory() as tmp:
            for i, stmt in enumerate(("self.assertEqual(1, 2)", "self.assertTrue(True)")):
                p = pathlib.Path(tmp) / f"e{i}.py"
                p.write_text(body.format(stmt), encoding="utf-8")
                res, _ = m["run_python_test"](pathlib.Path(tmp), p, "T", "test_x", "linux", name="x")
                self.assertEqual(res["status"], "error", (stmt, res))

    def test_proof_log_filters_same_name_by_card_file_then_keeps_skip_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = mkcard("P15-X33", kind="outer", tests=["tools/tests/this.py"],
                          cases=[mkcase("a", where="test:tools/tests/this.py"),
                                 mkcase("b", where="test:tools/tests/this.py")])
            cards = [c if c["id"] != "P15-X33" else card for c in outer_cards()]
            root = outer_repo(tmp, [], cards, merged=[], branch="task/P15-X33")
            write(root, "target/tdd/first/python.log",
                  "SKIPPED tools/tests/other.py::test_a\n"
                  "FAILED tools/tests/this.py::test_a - AssertionError: assert 1 == 2\n"
                  "FAILED tools/tests/this.py::test_b[one] - AssertionError: assert 1 == 2\n"
                  "SKIPPED tools/tests/this.py::test_b[two]\n")
            write_results(root, "target/tdd/first/junit.json", results(root, {"other": "passed"}))
            r = run_outer(root, "proof", "--card", "P15-X33", "--first", "target/tdd/first")
            got = json.loads((root / "target/tdd/proof.json").read_text(encoding="utf-8"))["cases"]
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(got["a"]["status"], "failed", got)
            self.assertTrue(got["a"]["assertion"], got)
            self.assertEqual(got["b"]["status"], "skipped", got)

    def test_mine_unattributed_xml_and_classname_less_xml_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(tmp, files={"tests/scenarios/Cargo.toml": '[package]\nname = "scenarios"\n',
                                           "tests/scenarios/tests/outer_x33.rs": "#[test]\nfn a(){}\n"})
            raw = write(root, "target/outer/raw.xml",
                        '<testsuites><testcase classname="scenarios::outer_x33" name="a"/></testsuites>')
            r = run_outer(root, "mine", "P15-X33", "--results", str(raw))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("commit", r.stdout + r.stderr)
            bad = write(root, "target/outer/bad.xml", '<testsuites><testcase name="a"/></testsuites>')
            m = outer_mod()
            data, err = m["load_results"](bad, root)
            self.assertIsNone(data)
            self.assertIn("unreadable results file", err or "")
            ok = write(root, "target/outer/ok.xml",
                       '<testsuites><testcase classname="scenarios::outer_x33" name="a"/></testsuites>')
            data, err = m["load_results"](ok, root)
            self.assertIsNone(err)
            self.assertEqual((data or {}).get("tests", [{}])[0].get("status"), "passed")


class SelfCheckL3(unittest.TestCase):
    def test_string_fn_and_phantom_markers_are_ignored(self):
        mod = outer_mod()
        for body in ('pub fn f() { let s = "via!(X)"; }\n',
                     'pub fn f() { let s = r#"mark!("x::y")"#; }\n',
                     'pub fn f() { let s = r#"hit!("x::y")"#; }\n'):
            self.assertEqual(mod["_collect_markers_from_texts"](
                [("crates/a/src/x.rs", body)]), [], body)
        with tempfile.TemporaryDirectory() as tmp:
            cards = outer_cards() + [
                mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/close.rs"]),
                mkcard("P15-V01", stage="1", owns=["crates/agent-runner/src/verify/frame.rs"]),
                mkcard("P15-X06", stage="1", kind="gate")]
            files = {
                "crates/agent-runner/src/budget/close.rs":
                    'pub fn close() { let s = "fn fake("; mark!("budget::close"); }\n',
                "crates/agent-runner/src/verify/frame.rs": "fn f() { budget::close(); }\n",
            }
            root = outer_repo(tmp, [], cards, merged=["P15-L03", "P15-V01"],
                              branch="task/P15-X06", files=files)
            write_results(root, "target/outer/results-linux.json", results(root, []))
            r = run_outer(root, "gate", "--on", "linux", "--merged", "P15-L03,P15-V01",
                          "--results", str(root / "target/outer/results-linux.json"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("not crossed yet: verify/frame -> budget::close", r.stdout + r.stderr)

    def test_stub_in_string_is_not_a_stub_macro(self):
        mod = outer_mod()
        cards = {c["id"]: c for c in outer_cards()}
        cards["P15-G01"] = mkcard("P15-G01", stage="1", owns=["crates/agent-std/src/a.rs"])
        for code in ('pub fn f() { let s = "stub!"; }\n',
                     'pub fn f() { let s = r#"stub!(\"P15-Z99\")"#; }\n'):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                write(root, "crates/agent-std/src/a.rs", code)
                self.assertEqual(mod["scan_errors"](root, {"outer": []}, cards, set()), ([], 0), code)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write(root, "crates/agent-std/src/a.rs", 'pub fn f() { stub!("P15-G01"); }\n')
            self.assertEqual(mod["scan_errors"](root, {"outer": []}, cards, set()), ([], 0))

    def test_two_markers_remove_one_is_reported(self):
        mod = outer_mod()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            init_repo(root, {
                "crates/agent-runner/src/budget/close.rs":
                    'pub fn close() { mark!("budget::close1"); mark!("budget::close2"); }\n',
                "docs/tasks/blocks.json": json.dumps({"outer": []}),
            }, branch="task/X")
            self.assertEqual(mod["marker_removed_errors"](root), [])
            write(root, "crates/agent-runner/src/budget/close.rs",
                  'pub fn close() { mark!("budget::close1"); }\n')
            git(root, "add", ".")
            git(root, "commit", "-m", "drop second marker")
            errs = mod["marker_removed_errors"](root)
            self.assertTrue(any("budget::close2" in e for e in errs), errs)

    def test_use_tree_and_turbofish_resolve_calls(self):
        mod = outer_mod()
        marker = 'pub fn close() { mark!("budget::close"); }\n'
        cases = {
            "list": "use crate::{budget::close, wait};\nfn f() { close(); }\n",
            "nested": "use crate::{budget::{close}};\nfn f() { close(); }\n",
            "module alias": "use crate::budget as b;\nfn f() { b::close(); }\n",
            "glob": "use crate::budget::*;\nfn f() { close(); }\n",
            "turbofish": "fn f() { budget::close::<i32>(); }\n",
            "fn alias": "use crate::budget::close as c;\nfn f() { c(); }\n",
        }
        for label, frame in cases.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                root = outer_repo(tmp, [], outer_cards(), files={
                    "crates/agent-runner/src/budget/close.rs": marker,
                    "crates/agent-runner/src/verify/frame.rs": frame})
                calls = mod["_func_calls_and_marked"](root)
                got = [tgt for rel, tgt, _ in calls if rel.endswith("verify/frame.rs")]
                self.assertIn("budget::close", got, (label, calls))
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [], outer_cards(), files={
                "crates/agent-runner/src/budget/close.rs": marker,
                "crates/agent-runner/src/verify/frame.rs":
                    "use crate::budget::*;\nfn f() { other(); }\n"})
            calls = mod["_func_calls_and_marked"](root)
            self.assertNotIn("budget::other", [tgt for rel, tgt, _ in calls if rel.endswith("frame.rs")])

    def test_empty_and_comment_only_scripts_are_empty_stubs(self):
        mod = outer_mod()
        for content in ("", "#!/bin/sh\n", "#!/bin/sh\n# nothing\n"):
            with self.subTest(content=content), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                write(root, "tools/x.sh", content)
                errs, stub_errors = mod["scan_errors"](root, {"outer": []}, {}, set())
                self.assertEqual(stub_errors, 1, errs)
                self.assertIn("tools/x.sh:1: empty script exits 0", errs[0])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write(root, "tools/x.sh", "#!/bin/sh\necho hi\n")
            self.assertEqual(mod["scan_errors"](root, {"outer": []}, {}, set()), ([], 0))

    def test_gate_global_error_marks_export_and_report_not_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", by=["P15-L07"], on=["linux", "macos", "windows"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"], branch="task/P15-L07",
                              files={"crates/agent-runner/src/db/x.rs":
                                     'fn f() { sql("UPDATE asks SET x=1"); }\n'})
            exp = pathlib.Path(tmp) / "exports"
            exp.mkdir()
            for system in ("linux", "macos", "windows"):
                write_results(root, f"target/outer/results-{system}.json",
                              results(root, [{"name": "a", "status": "passed", "output": ""}], system=system))
                r = run_outer(root, "gate", "--on", system, "--merged", "P15-L07",
                              "--results", str(root / f"target/outer/results-{system}.json"))
                self.assertEqual(r.returncode, 1, system + r.stdout + r.stderr)
                data = json.loads((root / f"target/outer/outer-results-{system}.json").read_text(encoding="utf-8"))
                self.assertTrue(data.get("gate_failed"), data)
                self.assertEqual(data["tests"][0]["status"], "passed", data)
                (exp / f"{system}.json").write_text(json.dumps(data), encoding="utf-8")
            r = run_outer(root, "report", "--dry-run", "--results", str(exp))
            out = r.stdout + r.stderr
            self.assertIn("block/books-1 pending", out)
            self.assertNotIn("block/books-1 success", out)

    def test_clean_gate_export_report_stays_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", by=["P15-L07"], on=["linux", "macos", "windows"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"], branch="task/P15-L07")
            exp = pathlib.Path(tmp) / "exports"
            exp.mkdir()
            for system in ("linux", "macos", "windows"):
                write_results(root, f"target/outer/results-{system}.json",
                              results(root, [{"name": "a", "status": "passed", "output": ""}], system=system))
                r = run_outer(root, "gate", "--on", system, "--merged", "P15-L07",
                              "--results", str(root / f"target/outer/results-{system}.json"))
                self.assertEqual(r.returncode, 0, system + r.stdout + r.stderr)
                data = json.loads((root / f"target/outer/outer-results-{system}.json").read_text(encoding="utf-8"))
                self.assertFalse(data.get("gate_failed"), data)
                (exp / f"{system}.json").write_text(json.dumps(data), encoding="utf-8")
            r = run_outer(root, "report", "--dry-run", "--results", str(exp))
            self.assertIn("block/books-1 success 1 of 1", r.stdout + r.stderr)

    def test_short_mark_is_red_from_code_even_with_short_or_missing_log(self):
        src = {"crates/agent-runner/src/db/end.rs": "fn x() { budget::close(1); }\n",
               "crates/agent-runner/src/budget/mod.rs": 'pub fn close() { mark!("close"); }\n'}
        cards = outer_cards() + [
            mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/end.rs"]),
            mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/mod.rs"])]
        for label, logs in (("missing", []),
                            ("short", ["fn close real crates/agent-runner/src/budget/mod.rs:2"] * 30)):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                root = outer_repo(tmp, [entry("a", card="P15-X07", by=["P15-R01", "P15-L03"])],
                                  cards, merged=["P15-R01", "P15-L03", "P15-X07"], files=src)
                write_results(root, "target/outer/results-linux.json",
                              results(root, [{"name": "a", "status": "passed", "output": ""}]))
                seam_file(root, "a", logs)
                r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"),
                              "--seam-log", str(root / "target/seam"))
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn('记号要写全：mark!("budget::close")', r.stdout + r.stderr)

    def test_single_check_failure_does_not_mark_gate_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", block="books", by=["P15-L07"], on=["linux", "macos", "windows"]),
                  entry("b", block="graph", by=["P15-F01"], on=["linux", "macos", "windows"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07", "P15-F01"],
                              branch="task/P15-L07")
            exp = pathlib.Path(tmp) / "exports"
            exp.mkdir()
            for system in ("linux", "macos", "windows"):
                write_results(root, f"target/outer/results-{system}.json", results(root, [
                    {"name": "a", "status": "failed", "output": "assertion failed"},
                    {"name": "b", "status": "passed", "output": ""}], system=system))
                r = run_outer(root, "gate", "--on", system, "--merged", "P15-L07,P15-F01",
                              "--results", str(root / f"target/outer/results-{system}.json"))
                self.assertEqual(r.returncode, 1, system + r.stdout + r.stderr)
                data = json.loads((root / f"target/outer/outer-results-{system}.json").read_text(encoding="utf-8"))
                self.assertFalse(data.get("gate_failed"), data)
                got = {t["name"]: t["status"] for t in data["tests"]}
                self.assertEqual(got, {"a": "failed", "b": "passed"}, data)
                (exp / f"{system}.json").write_text(json.dumps(data), encoding="utf-8")
            r = run_outer(root, "report", "--dry-run", "--results", str(exp))
            out = r.stdout + r.stderr
            self.assertIn("block/books-1 pending", out)
            self.assertIn("block/graph-1 success 1 of 1", out)
            self.assertNotIn("gate failed", out)

    def test_report_bad_results_files_make_block_pending_and_name_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            es = [entry("a", by=["P15-L07"], on=["linux", "macos", "windows"])]
            root = outer_repo(tmp, es, outer_cards(), merged=["P15-L07"], branch="task/P15-L07")
            d = root / "target/outer/results"
            for system in ("linux", "macos", "windows"):
                write_results(root, f"target/outer/results/{system}.json",
                              results(root, {"a": "passed"}, system=system))
            for name, text in (("stale.json", json.dumps(results(root, {"a": "failed"}, commit="0" * 40))),
                               ("broken.json", "{bad")):
                with self.subTest(name=name):
                    p = d / name
                    p.write_text(text, encoding="utf-8")
                    try:
                        r = run_outer(root, "report", "--dry-run", "--results", str(d), "--sha", head(root))
                        out = r.stdout + r.stderr
                        self.assertIn(name, out)
                        self.assertIn("block/books-1 pending", out)
                        self.assertNotIn("block/books-1 success", out)
                    finally:
                        p.unlink()
            r = run_outer(root, "report", "--dry-run", "--results", str(d), "--sha", head(root))
            self.assertIn("block/books-1 success 1 of 1", r.stdout + r.stderr)

    def test_filter_blocking_out_keeps_only_due(self):
        entries = [
            entry("a_due", on=["linux"], by=["P15-L08"]),
            entry("b_notdue", on=["linux"], by=["P15-L09"]),
            entry("c_macos", on=["macos"], by=["P15-L08"]),
            entry("d_nightly", on=["nightly"], by=["P15-L08"]),
            entry("e_nightly_notdue", on=["nightly"], by=["P15-L09"]),
            entry("f_hand", on=["hand"], by=["P15-L08"]),
            entry("g_real", level="eval", by=["P15-L08"]),
            entry("h_all", on=["linux", "macos", "windows"], by=["P15-L08"]),
        ]
        cards = outer_cards() + [mkcard("P15-L08", stage="1"), mkcard("P15-L09", stage="1"),
                                 mkcard("P15-X33", stage="1", kind="outer")]
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, entries, cards, merged=["P15-L08", "P15-X33"],
                              files={".config/nextest.toml": "[profile.ci]\n"})
            for system, expected in (("linux", {"a_due", "h_all"}),
                                     ("macos", {"c_macos", "h_all"}),
                                     ("nightly", {"a_due", "d_nightly", "h_all"})):
                cfg = root / f"target/block-{system}.toml"
                args = ["filter", "--on", system, "--not-due", "--merged", "P15-L08",
                        "--config-blocking-out", str(cfg)]
                if system == "nightly":
                    args += ["--runner-os", "linux"]
                r = run_outer(root, *args)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                m = re.search(r'^default-filter = "(.+)"$', cfg.read_text(encoding="utf-8"), re.M)
                self.assertIsNotNone(m, cfg.read_text(encoding="utf-8"))
                expr = m.group(1)
                allowed = {e["name"] for e in entries if f"test(/(^|::){e['name']}$/)" not in expr}
                self.assertEqual(allowed, expected, (system, expr))


if __name__ == "__main__":
    unittest.main()
