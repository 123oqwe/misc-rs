"""selftest.sh 并行分片的小样本测试（#448）；不跑整套 selftest。"""
import os
import pathlib
import shutil
import signal
import subprocess
import tempfile
import time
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


def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def wait_pid_dead(pid, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not pid_alive(pid):
            return True
        time.sleep(0.05)
    return False


def cleanup_pidfile(pidfile):
    try:
        pid = int(pathlib.Path(pidfile).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return
    if pid_alive(pid):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    wait_pid_dead(pid, 1.0)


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

    def test_printed_ran_count_does_not_inflate_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            body = (
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        print('Ran 7 tests in 0.001s')\n"
            )
            (root / "tools/tests/test_fake_ran.py").write_text(body, encoding="utf-8")
            r = run_selftest(root)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)

    def test_discovery_count_ignores_atexit_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            body = (
                "import atexit, unittest\n"
                "atexit.register(print, 'TEST_PROCESS_EXIT')\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        pass\n"
            )
            (root / "tools/tests/test_atexit.py").write_text(body, encoding="utf-8")
            r = run_selftest(root)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)

    def test_source_encoding_is_respected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            body = (
                b"# coding: latin-1\n"
                b"# caf\xe9\n"
                b"import unittest\n"
                b"class T(unittest.TestCase):\n"
                b"    def test_ok(self):\n"
                b"        pass\n"
            )
            (root / "tools/tests/test_latin.py").write_bytes(body)
            r = run_selftest(root)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)

    def test_discovery_subprocess_is_bounded_and_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            pidfile = root / "tools/tests/count-child.pid"
            body = (
                "import pathlib, subprocess, sys, time, unittest\n"
                "HERE = pathlib.Path(__file__).resolve().parent\n"
                "marker = HERE / 'seen'\n"
                "if marker.exists():\n"
                "    child = subprocess.Popen([sys.executable, '-c',\n"
                "                              'import time; time.sleep(5)'])\n"
                "    (HERE / 'count-child.pid').write_text(str(child.pid))\n"
                "    time.sleep(5)\n"
                "else:\n"
                "    marker.write_text('1')\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        pass\n"
            )
            (root / "tools/tests/test_block.py").write_text(body, encoding="utf-8")
            env = dict(os.environ, OA_SELFTEST_LIMIT="1")
            try:
                start = time.monotonic()
                r = subprocess.run(
                    ["bash", "tools/selftest.sh"], cwd=root, capture_output=True, text=True,
                    timeout=15, env=env)
                elapsed = time.monotonic() - start
                out = r.stdout + r.stderr
                self.assertNotEqual(r.returncode, 0, out)
                self.assertIn("test_block.py", out)
                self.assertLess(elapsed, 4, out)
                pid = int(pidfile.read_text(encoding="utf-8"))
                self.assertTrue(wait_pid_dead(pid), f"count child {pid} still alive")
            finally:
                cleanup_pidfile(pidfile)

    def test_nested_selftest_worker_is_stopped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            pidfile = root / "nested-worker.pid"
            nested_body = (
                "import os, pathlib, time, unittest\n"
                "class S(unittest.TestCase):\n"
                "    def test_sleep(self):\n"
                "        pathlib.Path(os.environ['OA_NESTED_PID']).write_text(str(os.getpid()))\n"
                "        time.sleep(30)\n"
            )
            outer_body = (
                "import os, pathlib, shutil, subprocess, unittest\n"
                "ROOT = pathlib.Path(__file__).resolve().parents[2]\n"
                "HERE = pathlib.Path(__file__).resolve().parent\n"
                "class T(unittest.TestCase):\n"
                "    def test_nested(self):\n"
                "        nr = HERE / 'nested'\n"
                "        (nr / 'tools/tests').mkdir(parents=True, exist_ok=True)\n"
                "        (nr / 'tools/lane_sim').mkdir(parents=True, exist_ok=True)\n"
                "        (nr / 'evals').mkdir(parents=True, exist_ok=True)\n"
                "        shutil.copyfile(ROOT / 'tools/selftest.sh', nr / 'tools/selftest.sh')\n"
                "        shutil.copyfile(ROOT / 'tools/lane_sim/run.sh',\n"
                "                        nr / 'tools/lane_sim/run.sh')\n"
                "        shutil.copyfile(ROOT / 'evals/test_graders.sh',\n"
                "                        nr / 'evals/test_graders.sh')\n"
                "        (nr / 'tools/tests/test_sleep.py').write_text(os.environ['OA_NESTED_BODY'])\n"
                "        env = dict(os.environ, OA_SELFTEST_LIMIT='30')\n"
                "        subprocess.run(['bash', 'tools/selftest.sh'], cwd=nr, env=env, timeout=28)\n"
            )
            (root / "tools/tests/test_nested.py").write_text(outer_body, encoding="utf-8")
            env = dict(os.environ, OA_SELFTEST_LIMIT="3", OA_NESTED_PID=str(pidfile),
                       OA_NESTED_BODY=nested_body)
            try:
                r = subprocess.run(
                    ["bash", "tools/selftest.sh"], cwd=root, capture_output=True, text=True,
                    timeout=20, env=env)
                out = r.stdout + r.stderr
                self.assertNotEqual(r.returncode, 0, out)
                self.assertIn("TIMED OUT: python tools/tests/test_nested.py T", out)
                pid = int(pidfile.read_text(encoding="utf-8"))
                self.assertTrue(wait_pid_dead(pid), f"nested worker {pid} still alive")
            finally:
                cleanup_pidfile(pidfile)

    def test_timed_out_test_keeps_output_and_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            pidfile = root / "tools/tests/timeout-child.pid"
            body = (
                "import pathlib, subprocess, sys, time, unittest\n"
                "class Slow(unittest.TestCase):\n"
                "    def test_slow(self):\n"
                "        child = subprocess.Popen([sys.executable, '-c',\n"
                "                                  'import time; time.sleep(30)'])\n"
                "        (pathlib.Path(__file__).resolve().parent / 'timeout-child.pid')"
                ".write_text(str(child.pid))\n"
                "        print('SLEEP_STARTED', flush=True)\n"
                "        # 等：睡够 30 秒，等 selftest 2 秒限时把它停掉\n"
                "        time.sleep(30)\n"
            )
            (root / "tools/tests/test_slow.py").write_text(body, encoding="utf-8")
            env = dict(os.environ, OA_SELFTEST_LIMIT="2")
            try:
                r = subprocess.run(
                    ["bash", "tools/selftest.sh"], cwd=root, capture_output=True, text=True,
                    timeout=30, env=env)
                out = r.stdout + r.stderr
                self.assertNotEqual(r.returncode, 0, out)
                self.assertIn("SLEEP_STARTED", out)
                self.assertIn("TIMED OUT: python tools/tests/test_slow.py Slow", out)
                pid = int(pidfile.read_text(encoding="utf-8"))
                self.assertTrue(wait_pid_dead(pid), f"timeout child {pid} still alive")
            finally:
                cleanup_pidfile(pidfile)


if __name__ == "__main__":
    unittest.main()
