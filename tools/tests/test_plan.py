"""tools/plan.py 字段类型报错、仓库名与重复测试文件声明（#394/#427/5068152588）。"""
import json
import pathlib
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLAN = ROOT / "tools" / "plan.py"
GATE = ROOT / "tools" / "gate.py"
CHECK_PATHS = ROOT / "tools" / "check_paths.py"
GIT_ID = ["-c", "user.name=test", "-c", "user.email=test@example.com"]


def write(root, rel, text="x\n"):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def mkcase(name="a_case", **kw):
    c = dict(name=name, kind="ok", given="g", when="w", then="确定的结果",
             where="self:tools/plan.py check")
    c.update(kw)
    return c


def mkcard(i, **kw):
    stage = kw.pop("stage", "1")
    cases = kw.pop("cases", [mkcase()])
    fields = {
        "id": i, "title": "t", "stage": stage, "tier": "normal", "size": "S",
        "what": "do it", "owns": [], "edits": [], "tests": [], "after": [],
        "covers": [], "read": [], "cases": cases, "red_cmd": "true", "green_cmd": "true",
        "contract": {"accept": "a", "reject": "b", "groups": [[1]], "bad_samples": []},
    }
    fields.update(kw)
    if "how" not in kw:
        fields["how"] = {
            "say": "做点真事让人用", "use": [], "change": [], "write": [],
            "steps": [{"do": "用 `tools/plan.py` 做事，产出结果",
                       "green": [c["name"] for c in cases]}],
            "red": f"{cases[0]['name']} 先红",
        }
    return fields


def mkold(i="P1-K98"):
    return {
        "id": i, "title": "old", "phase": 1, "tier": "strong", "size": "S",
        "owns": ["crates/a/src/a.rs"], "creates": [], "tests": ["crates/a/tests/t.rs"],
        "fixtures": [], "read": [], "needs_real": [], "after": [], "cases": [mkcase()],
        "red_cmd": "true", "green_cmd": "true",
    }


def base_root(tmp, files, extras=None):
    root = pathlib.Path(tmp)
    write(root, "docs/tasks/frozen.json",
          json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}))
    write(root, "docs/tasks/phase0.json", json.dumps({"tasks": [{
        "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L",
        "owns": [], "creates": ["**", "tools/plan.py", "tools/gate.py", "tools/outer.py"],
        "tests": [], "read": [], "needs_real": [], "cases": [],
        "red_cmd": "true", "green_cmd": "true",
    }]}))
    for name, tasks in files.items():
        write(root, "docs/tasks/" + name, json.dumps({"tasks": tasks}, ensure_ascii=False))
    for rel, text in (extras or {}).items():
        write(root, rel, text)
    return root


def run_plan(root, *args):
    return subprocess.run([sys.executable, "-I", str(PLAN), *args, "--root", str(root)],
                          capture_output=True, text=True)


def git(root, *args):
    return subprocess.run(["git", *GIT_ID, *args], cwd=root, capture_output=True, text=True)


def run_check(root):
    r = run_plan(root, "check")
    return r.returncode, r.stdout + r.stderr


def type_desc(ty, key):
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
    raise AssertionError(ty)


OLD_DESC = {str: "字符串", int: "整数", bool: "布尔值",
            "strs": "字符串列表", "cases": "用例数组"}


class PlanNamesChecks(unittest.TestCase):
    def _p15_batch(self, chooser):
        plan = runpy.run_path(str(PLAN))
        schema = dict(plan["P15_MUST"])
        schema.update(plan["P15_MAY"])
        cards, wants = [], []
        for idx, field in enumerate(sorted(schema), 1):
            ty = schema[field]
            card = mkcard(f"P15-A{idx:02d}")
            card[field] = chooser(ty, field)
            cards.append(card)
            name = f"p15-1-x.json 第 {idx} 张" if field == "id" else f"P15-A{idx:02d}"
            wants.append(f"{name}: field {field} has wrong type; expected {type_desc(ty, field)}")
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": cards})
            rc, out = run_check(root)
            self.assertEqual(rc, 1, out)
            self.assertNotIn("Traceback", out)
            for want in wants:
                self.assertIn(want, out)

    def test_p15_bad_field_types_are_named_with_expected_type(self):
        choosers = [
            lambda ty, field: "5" if ty is int else (1 if ty is bool else 5),
            lambda ty, field: None,
            lambda ty, field: "x" if ty in (list, dict) else [],
            lambda ty, field: ([{"x": 1}, 5] if field in ("cases", "speed", "replaces")
                               else (["ok", 5] if ty is list else [{}])),
        ]
        for i, chooser in enumerate(choosers):
            with self.subTest(chooser=i):
                self._p15_batch(chooser)

    def test_p15_case_field_types_are_named(self):
        string_fields = ("name", "kind", "given", "when", "then", "expect", "where", "run")
        bads = [(f, v, "string") for f in string_fields for v in (5, {}, [])]
        bads += [(f, v, "list of strings") for f in ("rule", "os") for v in (5, "x", {}, [5])]
        cards = []
        for idx, (field, bad, _desc) in enumerate(bads, 1):
            case = mkcase()
            case[field] = bad
            cards.append(mkcard(f"P15-A{idx:02d}", cases=[case]))
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": cards})
            rc, out = run_check(root)
            self.assertEqual(rc, 1, out)
            self.assertNotIn("Traceback", out)
            lines = out.splitlines()
            for idx, (field, _bad, desc) in enumerate(bads, 1):
                cid = f"P15-A{idx:02d}"
                needle = f"case field {field} has wrong type; expected {desc}"
                self.assertTrue(any(cid in line and needle in line for line in lines), (cid, needle))

    def test_old_card_bad_field_types_are_named_with_expected_type(self):
        plan = runpy.run_path(str(PLAN))
        schema = plan["FIELDS"]
        choosers = [
            lambda ty, field: ("x" if ty == "strs" else
                               (5 if ty == "cases" else
                                ("5" if ty is int else (1 if ty is bool else 5)))),
            lambda ty, field: None,
            lambda ty, field: (["ok", 5] if ty == "strs" else
                               ([{"name": "x", "given": "g", "when": "w", "then": "t"}, 5]
                                if ty == "cases" else [])),
        ]
        for ci, chooser in enumerate(choosers):
            cards, wants = [], []
            for idx, (field, (ty, _req)) in enumerate(sorted(schema.items()), 1):
                card = mkold()
                card[field] = chooser(ty, field)
                cards.append(card)
                name = f"cross.json 第 {idx} 张" if field == "id" else "P1-K98"
                wants.append(f"{name}: 字段 {field} 类型不对（该是 {OLD_DESC[ty]}）")
            with self.subTest(chooser=ci), tempfile.TemporaryDirectory() as tmp:
                root = base_root(tmp, {"cross.json": cards})
                rc, out = run_check(root)
                self.assertEqual(rc, 1, out)
                self.assertNotIn("Traceback", out)
                for want in wants:
                    self.assertIn(want, out)

    def test_by_wrong_types_never_crash(self):
        for bad in (5, "x", None, {}, [{}]):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01", by=bad)]})
                rc, out = run_check(root)
                self.assertEqual(rc, 1, out)
                self.assertNotIn("Traceback", out)
                self.assertIn("P15-E01: field by has wrong type", out)
                self.assertIn("expected list of strings", out)

    def test_challenges_manifest_top_level_array_is_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01")]},
                             extras={"docs/tasks/_p15-challenges.json": "[]\n"})
            rc, out = run_check(root)
            self.assertEqual(rc, 1, out)
            self.assertNotIn("Traceback", out)
            self.assertIn("_p15-challenges.json", out)
            self.assertIn("最外层要是对象", out)

    def test_trusted_repo_accepts_new_and_old_names(self):
        mod = runpy.run_path(str(PLAN))
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01")]})
            git(root, "init", "-b", "main")
            git(root, "add", ".")
            git(root, "commit", "-m", "[P1-X25] merge (#297)")
            sha = git(root, "rev-parse", "HEAD").stdout.strip()
            git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
            mod["TRUSTED_DONE"]["P1-X25"]["merge"] = sha
            for url in ("https://github.com/123oqwe/misc-rs.git",
                        "https://github.com/123oqwe/openagent.git",
                        "git@github.com:123oqwe/misc-rs.git",
                        "git@github.com:123oqwe/openagent.git",
                        "ssh://git@github.com/123oqwe/misc-rs.git"):
                with self.subTest(url=url):
                    git(root, "remote", "remove", "origin")
                    git(root, "remote", "add", "origin", url)
                    done, errs = mod["trusted_done_errors"](root)
                    self.assertIn("P1-X25", done, errs)
                    self.assertEqual([], errs)
            git(root, "remote", "set-url", "origin", "https://github.com/other/repo.git")
            done, errs = mod["trusted_done_errors"](root)
            self.assertNotIn("P1-X25", done)
            self.assertTrue(any("not the trusted repository" in e for e in errs))

    def test_gate_parity_accepts_new_and_old_repo_names(self):
        gate = runpy.run_path(str(GATE))
        for name in ("123oqwe/misc-rs", "123oqwe/openagent"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                write(tmp, "run.json", json.dumps({"repository": {"full_name": name}}))
                write(tmp, "jobs.json", json.dumps({"jobs": [], "total_count": 0}))
                _obs, errs = gate["_parity_inspect"](tmp, "a" * 40, "main", False)
                self.assertNotIn("run.json: 仓库不对", errs)
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "run.json", json.dumps({"repository": {"full_name": "other/repo"}}))
            write(tmp, "jobs.json", json.dumps({"jobs": [], "total_count": 0}))
            _obs, errs = gate["_parity_inspect"](tmp, "a" * 40, "main", False)
            self.assertIn("run.json: 仓库不对", errs)

    def test_check_paths_default_repo_is_new_name(self):
        text = CHECK_PATHS.read_text(encoding="utf-8")
        self.assertIn('or "123oqwe/misc-rs"', text)
        self.assertNotIn('or "123oqwe/openagent"', text)

    def test_docs_do_not_keep_private_repo_wording(self):
        old_words = "私有" + "时（现在）"
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        install = (ROOT / "install/README.md").read_text(encoding="utf-8")
        self.assertNotIn(old_words, readme)
        self.assertNotIn(old_words, install)
        self.assertIn("一条命令装好", readme)
        self.assertIn("一条命令装好", install)
        old_repo = "123oqwe/" + "openagent"
        self.assertNotIn(old_repo, readme)
        self.assertNotIn(old_repo, install)
        self.assertIn("github.com/123oqwe/misc-rs", install)

    def test_existing_test_file_in_two_cards_is_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = mkcard("P15-A01", tests=["crates/a/tests/old.rs"])
            b = mkcard("P15-A02", tests=["crates/a/tests/old.rs"])
            root = base_root(tmp, {"p15-1-x.json": [a, b]},
                             extras={"crates/a/tests/old.rs": "x\n"})
            rc, out = run_check(root)
            self.assertEqual(rc, 1, out)
            self.assertIn("tests 重名", out)
            self.assertIn("crates/a/tests/old.rs", out)

    def test_empty_id_reports_card_location(self):
        for bad in ("", " \t "):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                root = base_root(tmp, {"p15-1-x.json": [mkcard(bad, fixtures=5)]})
                rc, out = run_check(root)
                self.assertEqual(rc, 1, out)
                self.assertNotIn("Traceback", out)
                self.assertIn("p15-1-x.json 第 1 张: field fixtures has wrong type", out)
                self.assertNotIn("\n: field fixtures has wrong type", "\n" + out)

    def test_batch0_non_string_id_reports_located_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(
                tmp, {"p15-1-x.json": [mkcard("P15-A01")]},
                extras={"docs/proposals/p15/batch0-cards.json":
                        json.dumps({"tasks": [{"id": 5, "creates": ["x"]}]})})
            rc, out = run_check(root)
            self.assertEqual(rc, 1, out)
            self.assertNotIn("Traceback", out)
            self.assertIn("batch0-cards.json 第 1 张: field id has wrong type; expected string", out)

    def test_same_card_repeated_test_file_is_card_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = mkcard("P15-A01", tests=["crates/a/tests/old.rs", "crates/a/tests/old.rs"])
            root = base_root(tmp, {"p15-1-x.json": [card]},
                             extras={"crates/a/tests/old.rs": "x\n"})
            rc, out = run_check(root)
            self.assertEqual(rc, 1, out)
            self.assertIn("这张卡里写了两遍", out)
            self.assertNotIn("P15-A01, P15-A01", out)
            self.assertIn("crates/a/tests/old.rs", out)



class PlanWriteCheck(unittest.TestCase):
    def test_write_check_detects_changed_block_and_rewrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-A01")]})
            r = run_plan(root, "write")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            md = root / "docs" / "06-topology.md"
            original = md.read_text(encoding="utf-8")
            r = run_plan(root, "write", "--check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            mutated = original.replace("P0-G05", "P0-G0X", 1)
            self.assertNotEqual(mutated, original)
            md.write_text(mutated, encoding="utf-8")
            r = run_plan(root, "write", "--check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("docs/06-topology.md", r.stdout + r.stderr)
            self.assertEqual(md.read_text(encoding="utf-8"), mutated)
            r = run_plan(root, "write")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(md.read_text(encoding="utf-8"), original)
            r = run_plan(root, "write", "--check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class ConflictDetailChecks(unittest.TestCase):
    def test_legacy_card_blocked_by_running_and_selected_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_conf = mkold("P1-K98")
            old_conf["owns"] = ["crates/a/src/a.rs"]
            old_conf["tests"] = ["crates/a/tests/t.rs"]
            old_free = mkold("P1-K99")
            old_free["owns"] = ["crates/a/src/z.rs"]
            old_free["tests"] = ["crates/a/tests/z.rs"]
            p15 = mkcard("P15-A01", stage="1", owns=["crates/a/src/b.rs"],
                         edits=["crates/a/src/a.rs"])
            root = base_root(tmp, {"cross.json": [old_conf, old_free],
                                   "p15-1-x.json": [p15]}, extras={
                "crates/a/src/a.rs": "a\n", "crates/a/src/b.rs": "b\n",
                "crates/a/src/z.rs": "z\n", "crates/a/tests/t.rs": "t\n",
                "crates/a/tests/z.rs": "z\n"})
            write(root, "docs/tasks/frozen.json",
                  json.dumps({"frozen": [{"glob": "docs/**", "by": "P0-G05"}]}))
            r = run_plan(root, "next", "--merged", "P0-G05", "--running", "P15-A01")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("P1-K98", r.stdout)
            self.assertIn("P1-K99", r.stdout)
            r = run_plan(root, "next", "--merged", "P0-G05")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("P1-K98", r.stdout)
            self.assertIn("P15-A01", r.stdout)
            self.assertIn("P1-K99", r.stdout)


if __name__ == "__main__":
    unittest.main()
