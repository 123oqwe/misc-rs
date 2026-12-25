"""检查脚本的自测：tools/check_tdd.py、tools/check_paths.py、tools/card_id.sh、tools/check_elision.py。

每个用例在临时目录里建一个最小 git 仓库（docs/tasks/x.json 放一两张卡），造出分支和提交，
再用子进程跑仓库里的检查脚本，断言退出码和输出。只用标准库；CI 的 plan 作业跑 sh tools/selftest.sh。
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parent.parent
GIT_ID = ["-c", "user.name=test", "-c", "user.email=test@example.com"]

K98 = {"id": "P1-K98", "tests": ["crates/a/tests/t.rs"], "owns": ["crates/a/src/a.rs"]}
SKIP_CARDS = [
    {"id": "P1-K97", "trunk": True, "tests": ["crates/x/tests/t.rs"], "owns": []},
    {"id": "P1-G97", "tests": ["crates/x/tests/t.rs"], "owns": []},
    {"id": "P1-X97", "tests": ["crates/x/tests/t.rs"], "owns": []},
]


def git(root, *args):
    subprocess.run(["git", *GIT_ID, *args], cwd=root, check=True, capture_output=True, text=True)


def write(root, rel, text="x\n"):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


class ChecksTest(unittest.TestCase):
    def make_repo(self, root, tasks):
        git(root, "init", "-b", "main")
        write(root, "README.md", "# tmp\n")
        write(root, "docs/tasks/x.json", json.dumps({"tasks": tasks}))
        git(root, "add", "README.md", "docs/tasks/x.json")
        git(root, "commit", "-m", "init")

    def commit(self, root, *files, message="change"):
        git(root, "add", *files)
        git(root, "commit", "-m", message)

    def check(self, root, script, task):
        return subprocess.run(
            [sys.executable, "-I", str(TOOLS / script), "--task", task,
             "--base", "main", "--head", "HEAD", "--root", str(root)],
            capture_output=True, text=True,
        )

    def check_no_card(self, root):
        return subprocess.run(
            [sys.executable, "-I", str(TOOLS / "check_paths.py"), "--no-card",
             "--base", "main", "--head", "HEAD", "--root", str(root)],
            capture_output=True, text=True,
        )

    def run_required(self, tmp, invariants, junit_xml):
        write(tmp, "docs/04-spec/13-invariants.md", invariants)
        write(tmp, "tools/required_tests.txt", "")
        junit = pathlib.Path(tmp) / "junit.xml"
        junit.write_text(junit_xml, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-I", str(TOOLS / "check_required_tests.py"), str(junit), "--root", tmp],
            capture_output=True, text=True,
        )

    def card_id(self, branch, title):
        return subprocess.run(
            ["sh", str(TOOLS / "card_id.sh"), branch, title],
            capture_output=True, text=True,
        )

    def test_tdd_rejects_empty_first_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "task/P1-K98")
            git(tmp, "commit", "--allow-empty", "-m", "empty")
            write(tmp, "crates/a/src/a.rs")
            self.commit(tmp, "crates/a/src/a.rs")
            r = self.check(tmp, "check_tdd.py", "P1-K98")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("没有改本卡 tests 里的任何文件", out)

    def test_tdd_rejects_test_change_in_second_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "task/P1-K98")
            write(tmp, "crates/a/tests/t.rs")
            self.commit(tmp, "crates/a/tests/t.rs")
            write(tmp, "crates/a/tests/t.rs", "y\n")
            self.commit(tmp, "crates/a/tests/t.rs")
            r = self.check(tmp, "check_tdd.py", "P1-K98")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("不许再动测试文件", out)

    def test_tdd_and_paths_accept_red_then_green(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "task/P1-K98")
            write(tmp, "crates/a/tests/t.rs")
            self.commit(tmp, "crates/a/tests/t.rs")
            write(tmp, "crates/a/src/a.rs")
            self.commit(tmp, "crates/a/src/a.rs")
            tdd = self.check(tmp, "check_tdd.py", "P1-K98")
            self.assertEqual(tdd.returncode, 0, tdd.stdout + tdd.stderr)
            paths = self.check(tmp, "check_paths.py", "P1-K98")
            self.assertEqual(paths.returncode, 0, paths.stdout + paths.stderr)

    def test_tdd_skips_trunk_g_and_x_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, SKIP_CARDS)
            for task in ("P1-K97", "P1-G97", "P1-X97"):
                git(tmp, "checkout", "-B", f"task/{task}", "main")
                write(tmp, "README.md", f"changed by {task}\n")
                self.commit(tmp, "README.md")
                r = self.check(tmp, "check_tdd.py", task)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_paths_skips_trunk_and_g_but_checks_x(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, SKIP_CARDS)
            for task in ("P1-K97", "P1-G97", "P1-X97"):
                git(tmp, "checkout", "-B", f"task/{task}", "main")
                write(tmp, "README.md", f"changed by {task}\n")
                self.commit(tmp, "README.md")
                r = self.check(tmp, "check_paths.py", task)
                out = r.stdout + r.stderr
                if task == "P1-X97":
                    self.assertEqual(r.returncode, 1, out)
                    self.assertIn("不许改 README.md", out)
                else:
                    self.assertEqual(r.returncode, 0, out)

    def test_no_card_rejects_crates_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "feature/change")
            write(tmp, "crates/a/src/a.rs")
            self.commit(tmp, "crates/a/src/a.rs")
            r = self.check_no_card(tmp)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("没有卡号的 PR 不许改 crates/a/src/a.rs", out)
            self.assertIn("没有卡号的 PR 不许改 crates/，请开 task/<卡号> 分支", out)

    def test_no_card_accepts_docs_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "feature/docs")
            write(tmp, "docs/a.md", "new\n")
            self.commit(tmp, "docs/a.md")
            r = self.check_no_card(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_no_card_rejects_rename_out_of_crates(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            write(tmp, "crates/a/src/a.rs")
            self.commit(tmp, "crates/a/src/a.rs")
            git(tmp, "checkout", "-b", "feature/move")
            git(tmp, "mv", "crates/a/src/a.rs", "docs/a.rs")
            git(tmp, "commit", "-m", "rename")
            r = self.check_no_card(tmp)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("没有卡号的 PR 不许改 crates/a/src/a.rs", out)

    def test_required_missing_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_required(
                tmp,
                "| I1 | x | `crates/a/tests/gone.rs` · `t1` | y |\n",
                '<testsuites><testsuite name="s"><testcase classname="a::t" name="t1"/></testsuite></testsuites>',
            )
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("a::gone", out)

    def test_required_unknown_segment_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_required(
                tmp,
                "| I1 | x | 这一段不是测试 | y |\n",
                '<testsuites><testsuite name="s"><testcase classname="a::t" name="t1"/></testsuite></testsuites>',
            )
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 2, out)
            self.assertIn("这一段不是测试", out)

    def test_required_empty_table_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_required(
                tmp,
                "# 总表一行都没有\n",
                '<testsuites><testsuite name="s"><testcase classname="a::t" name="t1"/></testsuite></testsuites>',
            )
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 2, out)

    def test_card_id_rejects_title_card_on_other_branch(self):
        r = self.card_id("claude/x", "[P1-S29] x")
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stderr.strip())

        r = self.card_id("task/P1-S29", "[P1-S29] x")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "id=P1-S29")

        r = self.card_id("task/P1-S29", "[P1-S30] x")
        self.assertEqual(r.returncode, 1)

        r = self.card_id("claude/x", "fix typo")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "id=")

    def test_required_tests_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "docs/04-spec/13-invariants.md", "| I1 | x | `crates/a/tests/t.rs` · `t1` | y |\n")
            write(tmp, "crates/a/tests/t.rs", "fn t1() {}\n")
            write(tmp, "tools/required_tests.txt", "a::t t2\na::s *\n")
            junit = pathlib.Path(tmp) / "junit.xml"

            def run(xml):
                junit.write_text(xml, encoding="utf-8")
                return subprocess.run(
                    [sys.executable, "-I", str(TOOLS / "check_required_tests.py"), str(junit), "--root", tmp],
                    capture_output=True, text=True,
                )

            ok = (
                '<testsuites><testsuite name="s">'
                '<testcase classname="a::t" name="t1"/>'
                '<testcase classname="a::t" name="t2"/>'
                '<testcase classname="a::s" name="s1"/>'
                "</testsuite></testsuites>"
            )
            r = run(ok)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            missing = (
                '<testsuites><testsuite name="s">'
                '<testcase classname="a::t" name="t2"/>'
                '<testcase classname="a::s" name="s1"/>'
                "</testsuite></testsuites>"
            )
            r = run(missing)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("a::t t1", r.stdout + r.stderr)

            skipped = (
                '<testsuites><testsuite name="s">'
                '<testcase classname="a::t" name="t1"/>'
                '<testcase classname="a::t" name="t2"><skipped/></testcase>'
                '<testcase classname="a::s" name="s1"/>'
                "</testsuite></testsuites>"
            )
            r = run(skipped)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


    def elision(self, root):
        return subprocess.run(
            [sys.executable, "-I", str(TOOLS / "check_elision.py"), "--root", str(root)],
            capture_output=True, text=True,
        )

    def test_elision_only_proposal_root_and_exact_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "docs/04-spec/proposals/x.md", "TODO\n")
            write(tmp, "crates/a/src/proposals/x.rs", "// FIXME\n")
            write(tmp, "docs/tasks/x.json", '["等待补齐验收"]\n')
            write(tmp, "docs/04-spec/x.md", "等待补件\n待补件\n")
            r = self.elision(tmp)
            self.assertEqual(r.returncode, 1)
            for pos in ("proposals/x.md:1:", "proposals/x.rs:1:", "tasks/x.json:1:", "04-spec/x.md:2:"):
                self.assertIn(pos, r.stdout)
            self.assertNotIn("04-spec/x.md:1:", r.stdout)

    def test_elision_skips_proposals(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "docs/proposals/p15/a.md", "以后再说……\n")
            r = self.elision(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("docs/proposals/p15/a.md", r.stdout)

    def test_elision_still_checks_specs(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "docs/04-spec/a.md", "# a\n\n以后再说……\n缺附件时等待补件\n")
            r = self.elision(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("docs/04-spec/a.md:3: 省略号", r.stdout)
            self.assertNotIn("a.md:4", r.stdout)


    def test_batch0_dispatch_uses_the_authoritative_card(self):
        root = TOOLS.parent
        path = root / "docs/proposals/p15/batch0-cards.json"
        tasks = json.loads(path.read_text(encoding="utf-8"))["tasks"]
        self.assertEqual({t["id"] for t in tasks}, {f"P1-X{n}" for n in range(42, 59)})
        for task in tasks:
            with self.subTest(task=task["id"]):
                out = subprocess.run(
                    [sys.executable, "-I", str(TOOLS / "plan.py"), "card", task["id"]],
                    cwd=root, text=True, capture_output=True,
                )
                # 第一份与部分合入的树还没有第 2 份里的共同约定。
                # 这两张在缺文档的树上必须暂停，只能在完整树上派发。
                contract = "docs/proposals/p15/design/00-contract.md"
                if task["id"] in {"P1-X47", "P1-X49"} and not (root / contract).is_file():
                    self.assertEqual(out.returncode, 1)
                    self.assertIn(contract, out.stdout)
                    self.assertIn("暂停派发", out.stdout)
                    self.assertNotIn("## 批 0 权威卡", out.stdout)
                    continue
                self.assertEqual(out.returncode, 0, out.stderr + out.stdout[:300])
                self.assertIn("## 批 0 权威卡", out.stdout)
                before, raw = out.stdout.split("## 批 0 权威卡", 1)
                self.assertEqual(json.loads(raw), task)
                self.assertNotIn("你只许改这些文件", before)
                for key in ("owns", "edits", "tests"):
                    for name in task[key]:
                        self.assertIn("`" + name + "`", before)
                self.assertIn("RESULT.json", before)

    def test_batch0_bad_projection_never_grants_access(self):
        import runpy
        plan_module = runpy.run_path(str(TOOLS / "plan.py"))
        plan = plan_module["Plan"](TOOLS.parent)
        self.assertFalse(plan.errors, plan.errors[:2])
        plan.cards["P1-X58"]["tier"] = "cheap"
        text, errors = plan.render_card("P1-X58")
        self.assertTrue(errors)
        self.assertNotIn("## 批 0 权威卡", text)

    def test_batch0_rejects_redirected_read_and_extra_projection_grants(self):
        import runpy
        plan = runpy.run_path(str(TOOLS / "plan.py"))["Plan"](TOOLS.parent)
        self.assertFalse(plan.errors, plan.errors[:2])
        card = "P1-X58"
        original = plan.cards[card]
        for field, value in (
            ("read", [str(TOOLS.parent / r) for r in original["read"]]),
            ("owns", ["tools/plan.py"]),
            ("needs_real", ["tools/plan.py"]),
            ("trunk", False),
            ("reqs", ["P1-X43"]),
        ):
            with self.subTest(field=field):
                plan.cards[card] = {**original, field: value}
                text, errors = plan.render_card(card)
                self.assertTrue(errors, f"{field} 被接受")
                self.assertNotIn("## 批 0 权威卡", text)

    def test_batch0_rejects_invalid_path_or_incomplete_rename_before_dispatch(self):
        import runpy
        import shutil
        plan = runpy.run_path(str(TOOLS / "plan.py"))["Plan"](TOOLS.parent)
        self.assertFalse(plan.errors, plan.errors[:2])
        with tempfile.TemporaryDirectory() as tmp:
            plan.root = pathlib.Path(tmp)
            docs = plan.root / "docs/proposals/p15"
            docs.mkdir(parents=True)
            for filename in ("05-docs-change.md", "06-workflow.md"):
                shutil.copyfile(TOOLS.parent / "docs/proposals/p15" / filename, docs / filename)
            src = TOOLS.parent / "docs/proposals/p15/batch0-cards.json"
            for defect in ("valid", "outside", "short", "registry"):
                with self.subTest(defect=defect):
                    data = json.loads(src.read_text(encoding="utf-8"))
                    task = next(t for t in data["tasks"] if t["id"] == "P1-X44")
                    pairs = task["how"]["rename_pairs"]
                    if defect == "outside":
                        task["edits"].append("../unrelated")
                    if defect == "short":
                        pairs.pop()
                    if defect == "registry":
                        pairs[0] = ["docs/tasks/_p15-scope.json", "docs/tasks/p15-scope.json"]
                    (docs / src.name).write_text(json.dumps(data), encoding="utf-8")
                    text, errors = plan.render_card(task["id"])
                    self.assertEqual(bool(errors), defect != "valid", f"{defect} 的派发判断错误")
                    self.assertEqual("## 批 0 权威卡" in text, defect == "valid")


if __name__ == "__main__":
    unittest.main()
