#!/usr/bin/env python3
"""#476 每晚清单剩下的 4 处：修好的提交要真在后来绿的那晚里、每晚核账每系统齐、
重跑每一次都收、skip 只认 picker。"""
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

TOOLS = pathlib.Path(__file__).resolve().parent.parent
GIT = ["-c", "user.name=t", "-c", "user.email=t@example.com"]


def load_audit_tool():
    import importlib.util
    p = TOOLS / "gate_audit.py"
    spec = importlib.util.spec_from_file_location("gate_audit_left_under_test", str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(root, *args):
    return subprocess.run(["git", *GIT, *args], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


def write(root, rel, text):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def zip_bytes(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()


def green_jobs():
    return {"scenarios": "success", "crash": "success", "faults": "success"}


def red_jobs():
    return {"scenarios": "failure", "crash": "success", "faults": "success"}


def skip_jobs():
    return {"scenarios": "skipped", "crash": "skipped", "faults": "skipped"}


class NightlyLeftChecks(unittest.TestCase):
    def test_fixed_by_must_not_be_red_and_must_be_in_later_green_run(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()
            git(root, "init", "-b", "main")
            write(root, "base.txt", "base\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "base")
            base = git(root, "rev-parse", "HEAD")
            write(root, "red.txt", "red\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "red")
            red = git(root, "rev-parse", "HEAD")
            git(root, "checkout", "-b", "fix")
            write(root, "fix.txt", "fixed\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "fix")
            fix = git(root, "rev-parse", "HEAD")
            git(root, "checkout", "main")
            write(root, "fix.txt", "fixed\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "squash fix")
            squash_green = git(root, "rev-parse", "HEAD")
            git(root, "checkout", "-b", "unrelated", red)
            write(root, "unrelated.txt", "u\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "unrelated")
            unrelated = git(root, "rev-parse", "HEAD")
            git(root, "checkout", "main")
            git(root, "merge", "--no-ff", "fix", "-m", "merge fix")
            merged_green = git(root, "rev-parse", "HEAD")
            write(root, "fix.txt", "later change to same file\n")
            git(root, "add", ".")
            git(root, "commit", "-m", "later change")
            later_green = git(root, "rev-parse", "HEAD")

            def run_with(verdict, green_commit, fixed_by, green_id=9002):
                red_run = {"run": 9001, "commit": red, "skip": False, "jobs": red_jobs(), "needs_review": []}
                green_run = {"run": 9002, "commit": green_commit, "skip": False,
                             "jobs": green_jobs(), "needs_review": []}
                doc = {"commit": green_commit, "from": base, "last_green": green_commit, "runs": [red_run, green_run]}
                entry = {"commit": green_commit, "green_run": green_id}
                if fixed_by is not None:
                    entry["fixed_by"] = fixed_by
                if verdict:
                    entry["reason"] = verdict
                verdicts = {"commit": green_commit, "nightly": {"9001": entry}}
                return mod.nightly_errors(doc, verdicts, "1", green_commit, root=root)[0]

            # 样本：写红的那个提交自己，后来绿了也不算
            self.assertTrue(run_with(None, squash_green, red), "fixed_by=red 不应通过")
            # 短号写红的那个提交也不应通过
            self.assertTrue(run_with(None, squash_green, red[:12]), "fixed_by=red 短号不应通过")
            # 很早就在代码里的提交（红的提交的祖先）不应通过
            self.assertTrue(run_with(None, squash_green, base), "fixed_by=老提交不应通过")
            # 样本：写一个不相干的提交，后来绿了也不算
            self.assertTrue(run_with(None, squash_green, unrelated), "fixed_by=unrelated 不应通过")
            # 分支上的原提交（压成 main 的一个提交后就不在绿的那晚里）要报明白话
            branch_errs = run_with(None, squash_green, fix)
            self.assertTrue(branch_errs, "分支原提交不应通过")
            self.assertIn("找不到这个提交，要写合进 `main` 的那个，不是分支上的",
                          "\n".join(branch_errs))
            # 正常：写合进 main 的那个提交要认
            self.assertEqual(run_with(None, squash_green, squash_green), [])
            self.assertEqual(run_with(None, squash_green, squash_green[:12]), [])
            # 正常：中间又改过同一个文件照旧过
            self.assertEqual(run_with(None, later_green, squash_green), [])
            # 正常：修复本身在后来绿的那晚的历史里
            self.assertEqual(run_with(None, merged_green, fix), [])
            # 正常：架子坏了的走 reason，不要求 fixed_by
            self.assertEqual(run_with("test scaffold", squash_green, None), [])

    def test_nightly_audit_requires_every_system_unless_skipped(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            orig_json, orig_bytes = mod._gh_json, mod._gh_bytes
            try:
                z = zip_bytes({"a.json": json.dumps({"needs_review": []})})
                jobs = {"total_count": 3,
                        "jobs": [{"name": "scenarios", "conclusion": "success"},
                                 {"name": "crash", "conclusion": "success"},
                                 {"name": "faults", "conclusion": "success"}]}
                def fake_json(root_arg, repo, endpoint, timeout=60):
                    if endpoint.startswith("actions/runs/9001/jobs"):
                        return jobs, ""
                    if "/artifacts" in endpoint:
                        return {"artifacts": artifact_sets["artifacts"]}, ""
                    return None, "unexpected endpoint " + endpoint
                artifact_sets = {}
                mod._gh_json = fake_json
                mod._gh_bytes = lambda *a, **k: (z, "")
                # 一份核账产物都没有
                artifact_sets["artifacts"] = []
                row, err = mod._nightly_run_row(
                    root, "o/r", {"id": 9001, "head_sha": "a" * 40, "conclusion": "failure"})
                self.assertIsNone(row)
                self.assertIn("linux", err or "")
                self.assertIn("windows", err or "")
                # 少一个系统（真实 matrix os 名也要认）
                artifact_sets["artifacts"] = [
                    {"id": 1, "name": "nightly-audit-ubuntu-24.04"},
                    {"id": 2, "name": "nightly-audit-macos-15"},
                ]
                row, err = mod._nightly_run_row(
                    root, "o/r", {"id": 9001, "head_sha": "a" * 40, "conclusion": "failure"})
                self.assertIsNone(row)
                self.assertIn("windows", err or "")
                # 正常：三个系统都有
                artifact_sets["artifacts"] = [
                    {"id": 1, "name": "nightly-audit-ubuntu-24.04"},
                    {"id": 2, "name": "nightly-audit-macos-15"},
                    {"id": 3, "name": "nightly-audit-windows-2025"},
                ]
                row, err = mod._nightly_run_row(
                    root, "o/r", {"id": 9001, "head_sha": "a" * 40, "conclusion": "failure"})
                self.assertEqual(err, "")
                self.assertEqual(row["needs_review"], [])
            finally:
                mod._gh_json, mod._gh_bytes = orig_json, orig_bytes

    def test_reruns_keep_every_attempt_and_failure_stays_red(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            orig_json, orig_bytes = mod._gh_json, mod._gh_bytes
            seen = []
            jobs_rows = [
                {"name": "scenarios (ubuntu-24.04)", "conclusion": "failure", "run_attempt": 1},
                {"name": "crash", "conclusion": "success", "run_attempt": 1},
                {"name": "faults", "conclusion": "success", "run_attempt": 1},
                {"name": "scenarios (ubuntu-24.04)", "conclusion": "success", "run_attempt": 2},
                {"name": "crash", "conclusion": "success", "run_attempt": 2},
                {"name": "faults", "conclusion": "success", "run_attempt": 2},
            ]
            z = zip_bytes({"a.json": json.dumps({"needs_review": []})})
            artifacts = [{"id": i, "name": name} for i, name in enumerate(
                ("nightly-audit-ubuntu-24.04", "nightly-audit-macos-15", "nightly-audit-windows-2025"), 1)]
            def fake_json(root_arg, repo, endpoint, timeout=60):
                seen.append(endpoint)
                if endpoint.startswith("actions/runs/9001/jobs"):
                    return {"total_count": len(jobs_rows), "jobs": jobs_rows}, ""
                if "/artifacts" in endpoint:
                    return {"artifacts": artifacts}, ""
                return None, "unexpected endpoint " + endpoint
            mod._gh_json, mod._gh_bytes = fake_json, lambda *a, **k: (z, "")
            try:
                jobs, err = mod._run_jobs(root, "o/r", 9001)
                self.assertEqual(err, "")
                self.assertEqual(jobs["scenarios"], "failure")
                self.assertTrue(any("filter=all" in e and "actions/runs/9001/jobs" in e for e in seen), seen)
                row, rerr = mod._nightly_run_row(root, "o/r", {"id": 9001, "head_sha": "a" * 40,
                                                               "conclusion": "success"})
                self.assertEqual(rerr, "")
                self.assertEqual(row["jobs"]["scenarios"], "failure")
                attempts = {a["attempt"]: a["jobs"] for a in row["attempts"]}
                self.assertEqual(set(attempts), {1, 2})
                self.assertEqual(attempts[1]["scenarios"], "failure")
                self.assertEqual(attempts[2]["scenarios"], "success")
                doc = {"commit": "a" * 40, "from": "b" * 40, "last_green": "", "runs": [row]}
                errs, _ = mod.nightly_errors(doc, {}, "1", "a" * 40)
                self.assertTrue(any("9001" in e and "scenarios" in e for e in errs), errs)
            finally:
                mod._gh_json, mod._gh_bytes = orig_json, orig_bytes

    def test_jobs_pagination_uses_total_count_and_rejects_incomplete(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            orig = mod._gh_json
            seen = []
            first = [{"name": f"job{i}", "conclusion": "success", "run_attempt": 1} for i in range(100)]
            second = [{"name": "job100", "conclusion": "success", "run_attempt": 1}]
            def fake_json(root_arg, repo, endpoint, timeout=60):
                seen.append(endpoint)
                if endpoint.endswith("page=1"):
                    return {"total_count": 101, "jobs": first}, ""
                if endpoint.endswith("page=2"):
                    return {"total_count": 101, "jobs": second}, ""
                return None, "unexpected endpoint " + endpoint
            mod._gh_json = fake_json
            try:
                jobs, _attempts, err = mod._run_jobs_full(root, "o/r", 9001)
                self.assertEqual(err, "")
                self.assertEqual(len(jobs), 101)
                self.assertTrue(any("page=2" in e for e in seen), seen)
                def incomplete(root_arg, repo, endpoint, timeout=60):
                    if endpoint.endswith("page=1"):
                        return {"total_count": 150, "jobs": first}, ""
                    if endpoint.endswith("page=2"):
                        return {"total_count": 150, "jobs": []}, ""
                    return None, "unexpected endpoint " + endpoint
                mod._gh_json = incomplete
                jobs, _attempts, err = mod._run_jobs_full(root, "o/r", 9001)
                self.assertIsNone(jobs)
                self.assertIn("150", err or "")
            finally:
                mod._gh_json = orig

    def test_skip_needs_nightly_pick_output_skip(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            orig_json, orig_bytes = mod._gh_json, mod._gh_bytes
            commit = "a" * 40
            jobs = {"total_count": 3,
                    "jobs": [{"name": "scenarios", "conclusion": "skipped", "run_attempt": 1},
                             {"name": "crash", "conclusion": "skipped", "run_attempt": 1},
                             {"name": "faults", "conclusion": "skipped", "run_attempt": 1}]}
            artifacts = [{"id": i, "name": name} for i, name in enumerate(
                ("nightly-audit-ubuntu-24.04", "nightly-audit-macos-15", "nightly-audit-windows-2025"), 1)]
            arts = {"list": []}
            audit_zip = zip_bytes({"a.json": json.dumps({"needs_review": []})})
            def fake_json(root_arg, repo, endpoint, timeout=60):
                if endpoint.startswith("actions/runs/9001/jobs"):
                    return jobs, ""
                if "/artifacts" in endpoint:
                    return {"artifacts": arts["list"]}, ""
                return None, "unexpected endpoint " + endpoint
            def fake_bytes(root_arg, repo, endpoint, timeout=120):
                if endpoint.endswith("/logs"):
                    return arts["logs"], ""
                if endpoint.startswith("actions/artifacts/"):
                    return audit_zip, ""
                return None, "unexpected endpoint " + endpoint
            mod._gh_json, mod._gh_bytes = fake_json, fake_bytes
            try:
                # 作业全跳过但 picker 没输出 skip：前面的步骤坏了，不能当正常跳过
                arts["list"] = artifacts
                arts["logs"] = zip_bytes({"1_job.txt": "\ufeff2026-12-30T02:44:06.1154290Z cancelled\n"})
                raw_base = {"id": 9001, "head_sha": commit, "conclusion": "cancelled",
                            "created_at": "2026-12-28T02:00:00Z"}
                row, err = mod._nightly_run_row(root, "o/r", raw_base)
                self.assertEqual(err, "", err)
                self.assertFalse(row["skip"])
                doc = {"commit": commit, "from": "b" * 40, "last_green": commit, "runs": [row]}
                errs, _ = mod.nightly_errors(doc, {}, "1", commit)
                self.assertTrue(any("9001" in e and "scenarios" in e for e in errs), errs)
                # 别的步骤印了 skip / 挑选那步失败了，都不算
                skip_log = ("\ufeff2026-12-30T02:44:06.1154290Z ##[group]Run python3 -I tools/nightly_pick.py run\n"
                            "2026-12-30T02:44:06.1155000Z ##[endgroup]\n"
                            "2026-12-30T02:44:07.1154290Z skip\n")
                empty_pick = ("\ufeff2026-12-30T02:44:06.1154290Z ##[group]Run python3 -I tools/nightly_pick.py run\n"
                              "2026-12-30T02:44:06.1155000Z ##[endgroup]\n")
                arts["logs"] = zip_bytes({
                    "1_pick.txt": empty_pick,
                    "2_other.txt": "2026-12-30T02:44:08.0000000Z skip\n"})
                row, err = mod._nightly_run_row(root, "o/r", raw_base)
                self.assertFalse(row["skip"])
                fail_log = skip_log + "2026-12-30T02:44:08.1154290Z ##[error]Process completed with exit code 1.\n"
                arts["logs"] = zip_bytes({"1_pick.txt": fail_log})
                row, err = mod._nightly_run_row(root, "o/r", raw_base)
                self.assertFalse(row["skip"])
                # 整个作业红了：哪怕那一步自己的日志里有 skip 也不算
                arts["logs"] = zip_bytes({
                    "1_pick.txt": fail_log,
                    "pick/3_nightly_pick.py run.txt": skip_log})
                row, err = mod._nightly_run_row(root, "o/r", raw_base)
                self.assertFalse(row["skip"])
                other_log = ("\ufeff2026-12-30T02:44:06.1154290Z ##[group]Run echo other\n"
                             "2026-12-30T02:44:06.1155000Z ##[endgroup]\n"
                             "2026-12-30T02:44:07.1154290Z skip\n"
                             "2026-12-30T02:44:08.0000000Z ##[group]Run python3 -I tools/nightly_pick.py run\n"
                             "2026-12-30T02:44:08.1000000Z ##[endgroup]\n")
                arts["logs"] = zip_bytes({"1_job.txt": other_log})
                row, err = mod._nightly_run_row(root, "o/r", raw_base)
                self.assertFalse(row["skip"])
                # 正常：nightly_pick.py run 这步真输出了 skip（跳过的那晚不要求核账）
                arts["list"] = []
                arts["logs"] = zip_bytes({"1_job.txt": skip_log})
                row, err = mod._nightly_run_row(root, "o/r", dict(raw_base, conclusion="success"))
                self.assertEqual(err, "", err)
                self.assertTrue(row["skip"])
                self.assertEqual(row.get("picker"), "skip")
                green = {"run": 9000, "commit": commit, "created_at": "2026-12-27T02:00:00Z",
                         "conclusion": "success", "skip": False, "jobs": green_jobs(), "needs_review": []}
                row["created_at"] = "2026-12-28T02:00:00Z"
                doc = {"commit": commit, "from": "b" * 40, "last_green": commit, "runs": [green, row]}
                errs, _ = mod.nightly_errors(doc, {}, "1", commit)
                self.assertEqual(errs, [], errs)
            finally:
                mod._gh_json, mod._gh_bytes = orig_json, orig_bytes


class Issue502JobsTotalCountChecks(unittest.TestCase):
    def test_jobs_response_without_total_count_is_error(self):
        for count in (100, 3):
            with self.subTest(count=count):
                mod = load_audit_tool()
                orig = mod._gh_json
                rows = [{"name": f"job{i}", "conclusion": "success", "run_attempt": 1}
                        for i in range(count)]
                mod._gh_json = lambda root, repo, endpoint, timeout=60: ({"jobs": rows}, "")
                try:
                    jobs, attempts, err = mod._run_jobs_full("", "o/r", 9001)
                    self.assertIsNone(jobs)
                    self.assertIsNone(attempts)
                    self.assertIn("total_count", err or "")
                finally:
                    mod._gh_json = orig


if __name__ == "__main__":
    unittest.main()
