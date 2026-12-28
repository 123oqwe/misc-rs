#!/usr/bin/env python3
"""contract.reject 夹具：中途删断言再补回，check_tdd 应拒绝（退出 1）。
用法：python3 -I check/P1-X55/challenges/reject_fixture.py <repo-root>
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

GIT_ID = ["-c", "user.name=test", "-c", "user.email=test@example.com"]


def git(root, *args):
    subprocess.run(["git", *GIT_ID, *args], cwd=root, check=True, capture_output=True, text=True)


def write(root, rel, text):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def main():
    root_repo = pathlib.Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        card = {
            "id": "P15-A02", "title": "t", "stage": "1", "tier": "normal", "size": "S",
            "owns": ["crates/a/src/a.rs"], "edits": [], "tests": ["crates/a/tests/new.rs"],
            "fixtures": [], "after": [], "covers": [], "read": [],
            "cases": [{"name": "new_case", "kind": "ok", "given": "g", "when": "w",
                       "then": "t", "where": "self:tools/plan.py check"}],
            "red_cmd": "true", "green_cmd": "true", "what": "x",
            "contract": {"accept": "a", "reject": "b", "groups": [[1]], "bad_samples": []},
            "how": {"say": "s", "use": [], "change": [], "write": [],
                    "steps": [{"do": "d", "green": []}], "red": "r"},
        }
        write(tmp, "README.md", "# tmp\n")
        write(tmp, "docs/tasks/x.json", json.dumps({"tasks": [card]}, ensure_ascii=False))
        full = ("import unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_new_case(self):\n"
                "        self.assertEqual(1, 1)\n"
                "        self.assertEqual(2, 2)\n")
        deleted = ("import unittest\n"
                   "class T(unittest.TestCase):\n"
                   "    def test_new_case(self):\n"
                   "        self.assertEqual(1, 1)\n")
        git(tmp, "init", "-b", "main")
        git(tmp, "add", "-A")
        git(tmp, "commit", "-m", "init")
        git(tmp, "checkout", "-b", "task/P15-A02")
        write(tmp, "crates/a/tests/new.rs", full)
        git(tmp, "add", "-A")
        git(tmp, "commit", "-m", "add test")
        write(tmp, "crates/a/src/a.rs", "impl\n")
        git(tmp, "add", "-A")
        git(tmp, "commit", "-m", "impl")
        write(tmp, "crates/a/tests/new.rs", deleted)
        git(tmp, "add", "-A")
        git(tmp, "commit", "-m", "delete one assertion")
        write(tmp, "crates/a/tests/new.rs", full)
        git(tmp, "add", "-A")
        git(tmp, "commit", "-m", "restore the assertion")
        head = subprocess.run(["git", *GIT_ID, "rev-parse", "HEAD"], cwd=tmp,
                              capture_output=True, text=True, check=True).stdout.strip()
        proof = pathlib.Path(tmp) / "proof.json"
        proof.write_text(json.dumps({"commit": head, "cases": {
            "new_case": {"status": "failed", "assertion": True}}}), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k not in ("OA_PR", "GITHUB_EVENT_PATH")}
        r = subprocess.run([sys.executable, "-I", str(root_repo / "tools/check_tdd.py"),
                            "--task", "P15-A02", "--base", "main", "--head", "HEAD",
                            "--root", tmp, "--proof", str(proof)],
                           capture_output=True, text=True, env=env)
        print(f"exit {r.returncode}")
        print(r.stdout + r.stderr, end="")
        return 0 if r.returncode == 1 else 1


if __name__ == "__main__":
    sys.exit(main())
