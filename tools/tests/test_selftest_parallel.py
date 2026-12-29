"""selftest.sh 并行分片的小样本测试（#448）；不跑整套 selftest。"""
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def make_repo(tmp):
    root = pathlib.Path(tmp)
    (root / "tools/tests").mkdir(parents=True)
    shutil.copyfile(ROOT / "tools/selftest.sh", root / "tools/selftest.sh")
    lane = root / "tools/lane_sim"
    lane.mkdir()
    (lane / "run.sh").write_text(
        "#!/bin/sh\n"
        "if [ \"$1\" = \"no-such-scenario\" ]; then\n"
        "  echo \"没有这个场景：no-such-scenario\" >&2\n"
        "  exit 2\n"
        "fi\n"
        "exit 0\n",
        encoding="utf-8",
    )
    (root / "evals").mkdir()
    (root / "evals/test_graders.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    return root


def run_selftest(root):
    return subprocess.run(
        ["bash", "tools/selftest.sh"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=60,
    )


def barrier_body(name, tag, peers, print_lines):
    lines = [
        "import pathlib, time, unittest",
        "HERE = pathlib.Path(__file__).resolve().parent",
        f"class {name}(unittest.TestCase):",
        f"    def test_{tag.lower()}(self):",
        f"        (HERE / '{tag}.ready').write_text('1')",
        "        deadline = time.monotonic() + 5",
        f"        for peer in {list(peers)!r}:",
        "            while not (HERE / f'{peer}.ready').exists():",
        "                if time.monotonic() > deadline:",
        "                    self.fail(f'等不到 {peer}')",
        "                time.sleep(0.01)",
    ]
    for line in print_lines:
        lines.append(f"        print('{line}')")
    return "\n".join(lines) + "\n"


class SelftestParallelChecks(unittest.TestCase):
    def test_files_run_together_and_output_is_grouped_sorted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            tests = root / "tools/tests"
            (tests / "test_a.py").write_text(
                barrier_body("A", "a", ["b"], ["A1", "A2"]), encoding="utf-8")
            (tests / "test_b.py").write_text(
                barrier_body("B", "b", ["a"], ["B1", "B2"]), encoding="utf-8")
            r = run_selftest(root)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertLess(out.index("A1"), out.index("A2"))
            self.assertLess(out.index("A2"), out.index("B1"))
            self.assertLess(out.index("B1"), out.index("B2"))

    def test_test_checks_classes_run_as_four_concurrent_shards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            tags = ["a", "b", "c", "d"]
            bodies = []
            for i, tag in enumerate(tags):
                peers = [t for t in tags if t != tag]
                bodies.append(barrier_body(tag.upper(), tag, peers, [f"{tag.upper()}_RAN"]))
            guard = "\nif __name__ == '__main__':\n    unittest.main()\n"
            body = "\n".join(bodies) + guard
            (root / "tools/tests/test_checks.py").write_text(body, encoding="utf-8")
            r = run_selftest(root)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            for tag in tags:
                self.assertEqual(out.count(f"{tag.upper()}_RAN"), 1, out)
            self.assertEqual(out.count("Ran 1 test"), 4, out)

    def test_two_failing_files_are_both_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            fail = (
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_bad(self):\n"
                "        self.assertEqual(1, 2)\n"
            )
            ok = (
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertEqual(1, 1)\n"
            )
            (root / "tools/tests/test_fail_a.py").write_text(fail, encoding="utf-8")
            (root / "tools/tests/test_fail_b.py").write_text(fail, encoding="utf-8")
            (root / "tools/tests/test_ok.py").write_text(ok, encoding="utf-8")
            r = run_selftest(root)
            out = r.stdout + r.stderr
            self.assertNotEqual(r.returncode, 0, out)
            self.assertIn("FAILED: python tools/tests/test_fail_a.py", out)
            self.assertIn("FAILED: python tools/tests/test_fail_b.py", out)
            self.assertNotIn("FAILED: python tools/tests/test_ok.py", out)

    def test_split_count_mismatch_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            body = (
                "import unittest\n"
                "class A(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        pass\n"
                "B = type('B', (unittest.TestCase,), {'test_extra': lambda self: None})\n"
                "if __name__ == '__main__':\n"
                "    unittest.main()\n"
            )
            (root / "tools/tests/test_checks.py").write_text(body, encoding="utf-8")
            r = run_selftest(root)
            out = r.stdout + r.stderr
            self.assertNotEqual(r.returncode, 0, out)
            self.assertIn("FAILED: python tools/tests/test_checks.py", out)

    def test_only_the_stuck_one_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            body = (
                "import time, unittest\n"
                "class A(unittest.TestCase):\n"
                "    def test_stuck(self):\n"
                "        print('A_STARTED', flush=True)\n"
                "        # 等：睡够 30 秒，等 selftest 2 秒限时把它停掉\n"
                "        time.sleep(30)\n"
                "class B(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        print('B_DONE', flush=True)\n"
                "if __name__ == '__main__':\n"
                "    unittest.main()\n"
            )
            (root / "tools/tests/test_checks.py").write_text(body, encoding="utf-8")
            z_body = (
                "import unittest\n"
                "class Z(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        print('Z_DONE', flush=True)\n"
            )
            (root / "tools/tests/test_z.py").write_text(z_body, encoding="utf-8")
            env = dict(os.environ, OA_SELFTEST_LIMIT="2")
            r = subprocess.run(
                ["bash", "tools/selftest.sh"], cwd=root, capture_output=True, text=True,
                timeout=30, env=env)
            out = r.stdout + r.stderr
            self.assertNotEqual(r.returncode, 0, out)
            timeouts = [l for l in out.splitlines() if l.startswith("TIMED OUT:")]
            self.assertEqual(timeouts, ["TIMED OUT: python tools/tests/test_checks.py A"], out)
            failed = [l for l in out.splitlines() if l.startswith("FAILED: python")]
            self.assertIn("FAILED: python tools/tests/test_checks.py", failed)
            self.assertNotIn("FAILED: python tools/tests/test_z.py", failed)
            self.assertIn("A_STARTED", out)
            self.assertIn("B_DONE", out)
            self.assertIn("Z_DONE", out)

    def test_timed_out_test_keeps_output_and_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            body = (
                "import time, unittest\n"
                "class Slow(unittest.TestCase):\n"
                "    def test_slow(self):\n"
                "        print('SLEEP_STARTED', flush=True)\n"
                "        # 等：睡够 30 秒，等 selftest 2 秒限时把它停掉\n"
                "        time.sleep(30)\n"
            )
            (root / "tools/tests/test_slow.py").write_text(body, encoding="utf-8")
            env = dict(os.environ, OA_SELFTEST_LIMIT="2")
            r = subprocess.run(
                ["bash", "tools/selftest.sh"], cwd=root, capture_output=True, text=True,
                timeout=30, env=env)
            out = r.stdout + r.stderr
            self.assertNotEqual(r.returncode, 0, out)
            self.assertIn("SLEEP_STARTED", out)
            self.assertIn("TIMED OUT: python tools/tests/test_slow.py Slow", out)


if __name__ == "__main__":
    unittest.main()
