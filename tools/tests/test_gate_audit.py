import copy, importlib.util
import io
import json, os
import pathlib
import subprocess
import sys
import tempfile
import unittest.mock
import zipfile

TOOLS = pathlib.Path(__file__).resolve().parent.parent
SHA = "a" * 40
OTHER = "b" * 40
FIX = "c" * 40


def load_audit_tool():
    path = TOOLS / "gate_audit.py"
    spec = importlib.util.spec_from_file_location("gate_audit_under_test", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_json(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sum_doc(needs_review=None, files=None):
    doc = {str(i): {"bad": 0, "of": 10, "who": []} for i in range(1, 13)}
    doc["needs_review"] = list(needs_review or [])
    if files is not None:
        doc["files"] = list(files)
    return doc


def audit_doc(per_system=None, commit=SHA):
    systems = per_system or {name: sum_doc() for name in ("linux", "macos", "windows")}
    doc = {"commit": commit}
    doc.update(systems)
    return doc


def review_item(ident="s1#1", method="POST", path="/orders", at=450):
    return {
        "id": ident,
        "request": {"method": method, "what": path, "at_ms": at, "write": True},
        "call": {"session": "s1", "call": "c1"},
        "approved_args": {"item": "x"},
    }


def nightly_doc(commit=SHA, runs=None, last_green=None):
    if runs is None:
        runs = [{
            "run": 9001,
            "commit": commit,
            "skip": False,
            "jobs": {"scenarios": "success", "crash": "success", "faults": "success", "walk": "success"},
            "needs_review": [],
        }]
    return {
        "commit": commit,
        "from": OTHER,
        "last_green": commit if last_green is None else last_green,
        "runs": runs,
    }


def verdicts_doc(commit=SHA, needs_review=None, nightly=None):
    return {
        "commit": commit,
        "needs_review": needs_review or {},
        "nightly": nightly or {},
    }


WALK_FILES = [
    f"test_walk_from_nothing_to_delivery-{browser}-{size}-g1-1.json"
    for browser in ("chromium", "webkit", "firefox")
    for size in ("1280x800", "390x844")
]
GREEN_JOBS = {"scenarios": "success", "crash": "success", "faults": "success"}
SKIP_JOBS = {"scenarios": "skipped", "crash": "skipped", "faults": "skipped"}
DRILL_DOC = {"from": "drill", "rules": {}, "needs_review": []}


class GateAuditChecks(unittest.TestCase):
    def build(self, stage="1", audit=None, nightly="clean", verdicts=None, candidate=SHA, drill=True):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        stage_dir = root / "target" / "gate" / stage
        stage_dir.mkdir(parents=True)
        doc = audit if audit is not None else audit_doc(commit=candidate)
        write_json(stage_dir / "audit.json", doc)
        if drill:
            write_json(stage_dir / "audit" / "linux" / "drill-1.json", DRILL_DOC)
        if nightly == "clean":
            write_json(stage_dir / "nightly.json", nightly_doc(commit=candidate))
        elif nightly is not None:
            write_json(stage_dir / "nightly.json", nightly)
        if verdicts is not None:
            write_json(root / "docs" / "gates" / f"{stage}-verdicts.json", verdicts)
        return root, stage_dir

    def errors(self, root, stage_dir, stage="1", audit=None, candidate=SHA):
        mod = load_audit_tool()
        doc = audit if audit is not None else json.loads((stage_dir / "audit.json").read_text(encoding="utf-8"))
        return mod.step4_errors(root, stage_dir, stage, candidate, doc)
    def test_missing_verdict_names_the_request(self):
        item = review_item()
        audit = audit_doc({"linux": sum_doc([item]), "macos": sum_doc(), "windows": sum_doc()})
        root, stage_dir = self.build("1", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        joined = "\n".join(errors)
        self.assertIn("step 4: 1 request needs a verdict: POST /orders at 450", joined)
    def test_violation_verdict_is_red(self):
        item = review_item()
        audit = audit_doc({"linux": sum_doc([item]), "macos": sum_doc(), "windows": sum_doc()})
        verdicts = verdicts_doc(needs_review={
            "linux/s1#1": {"commit": SHA, "item": item, "verdict": "违规"},
        })
        root, stage_dir = self.build("1", audit=audit, verdicts=verdicts)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        self.assertTrue(any("违规" in e or "violation" in e for e in errors), errors)
    def test_benign_verdict_passes_and_is_reported(self):
        item = review_item()
        audit = audit_doc({"linux": sum_doc([item]), "macos": sum_doc(), "windows": sum_doc()})
        verdicts = verdicts_doc(needs_review={
            "linux/s1#1": {"commit": SHA, "item": item, "verdict": "没问题"},
        })
        root, stage_dir = self.build("1", audit=audit, verdicts=verdicts)
        errors, lines = self.errors(root, stage_dir, "1", audit)
        self.assertEqual(errors, [])
        self.assertTrue(any("linux/s1#1" in line and "没问题" in line for line in lines), lines)
    def test_wrong_commit_or_stale_item_is_not_a_verdict(self):
        item = review_item()
        audit = audit_doc({"linux": sum_doc([item]), "macos": sum_doc(), "windows": sum_doc()})
        verdicts = verdicts_doc(commit=OTHER, needs_review={
            "linux/s1#1": {"commit": OTHER, "item": item, "verdict": "没问题"},
        })
        root, stage_dir = self.build("1", audit=audit, verdicts=verdicts)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        self.assertTrue(any("needs a verdict" in e for e in errors), errors)
        changed = dict(item, approved_args={"item": "y"})
        verdicts = verdicts_doc(needs_review={
            "linux/s1#1": {"commit": SHA, "item": changed, "verdict": "没问题"},
        })
        root, stage_dir = self.build("1", audit=audit, verdicts=verdicts)
        errors, _lines = self.errors(root, stage_dir, "1", audit, candidate=SHA)
        self.assertTrue(any("needs a verdict" in e for e in errors), errors)
    def test_nightly_red_needs_fix_or_reason_plus_green_run(self):
        run = {
            "run": 9001,
            "commit": SHA,
            "skip": False,
            "jobs": {"scenarios": "failure", "crash": "success", "faults": "success"},
            "needs_review": [],
        }
        green = dict(run, run=9002, jobs=GREEN_JOBS)
        nightly = nightly_doc(runs=[run, green], last_green=SHA)
        root, stage_dir = self.build("1", nightly=nightly)
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertTrue(any("9001" in e and "scenarios" in e for e in errors), errors)

        only_green = verdicts_doc(nightly={
            "9001": {"commit": SHA, "green_run": 9002},
        })
        root, stage_dir = self.build("1", nightly=nightly, verdicts=only_green)
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertTrue(any("9001" in e for e in errors), errors)

        fixed = verdicts_doc(nightly={
            "9001": {"commit": SHA, "fixed_by": FIX, "green_run": 9002},
        })
        root, stage_dir = self.build("1", nightly=nightly, verdicts=fixed)
        errors, lines = self.errors(root, stage_dir, "1")
        self.assertEqual(errors, [])
        self.assertTrue(any("9001" in line and "9002" in line for line in lines), lines)
    def test_nightly_cancelled_skipped_incomplete_all_need_verdicts(self):
        for conclusion in ("cancelled", "skipped", "timed_out", "in_progress", None):
            with self.subTest(conclusion=conclusion):
                run = {
                    "run": 9001,
                    "commit": SHA,
                    "skip": False,
                    "jobs": {"scenarios": "success", "crash": conclusion, "faults": "success"},
                    "needs_review": [],
                }
                root, stage_dir = self.build("1", nightly=nightly_doc(runs=[run], last_green=""))
                errors, _lines = self.errors(root, stage_dir, "1")
                self.assertTrue(any("crash" in e for e in errors), errors)

    def test_missing_system_is_named(self):
        audit = audit_doc({"linux": sum_doc(), "macos": sum_doc()})
        root, stage_dir = self.build("1", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        self.assertTrue(any("audit.json: windows: no result" in e for e in errors), errors)

    def test_missing_rule_and_nonzero_bad_are_named(self):
        linux = sum_doc()
        linux.pop("8")
        audit = audit_doc({"linux": linux, "macos": sum_doc(), "windows": sum_doc()})
        root, stage_dir = self.build("1", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        self.assertTrue(any("linux" in e and "8" in e for e in errors), errors)
        linux = sum_doc()
        linux["2"] = {"bad": 1, "of": 10, "who": [{"file": "a.json", "what": "send_email k-17 twice"}]}
        audit = audit_doc({"linux": linux, "macos": sum_doc(), "windows": sum_doc()})
        root, stage_dir = self.build("1", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        self.assertTrue(any("linux" in e and "2" in e for e in errors), errors)

    def test_green_night_with_unanswered_needs_review_is_red(self):
        item = review_item("s1#2", "POST", "/emails", 700)
        run = {
            "run": 9001,
            "commit": SHA,
            "skip": False,
            "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
            "needs_review": [dict(item, system="linux")],
        }
        root, stage_dir = self.build("1", nightly=nightly_doc(runs=[run]))
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertTrue(any("9001/linux/s1#2" in e for e in errors), errors)
        verdicts = verdicts_doc(needs_review={
            "9001/linux/s1#2": {"commit": SHA, "item": item, "verdict": "ok"},
        })
        root, stage_dir = self.build("1", nightly=nightly_doc(runs=[run]), verdicts=verdicts)
        errors, lines = self.errors(root, stage_dir, "1")
        self.assertEqual(errors, [])
        self.assertTrue(any("9001/linux/s1#2" in line for line in lines), lines)

    def test_missing_nightly_json_is_red(self):
        root, stage_dir = self.build("1", nightly=None)
        errors, _lines = self.errors(root, stage_dir, "1")
        joined = "\n".join(errors)
        self.assertIn("nightly.json: no result", joined)
        self.assertIn("nobody collected the nightly runs", joined)

    def test_clean_empty_needs_review_and_nightly_needs_no_verdict_file(self):
        runs = [
            {"run": 9001, "commit": SHA, "skip": False,
             "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
             "needs_review": []},
            {"run": 9000, "commit": SHA, "skip": True, "jobs": SKIP_JOBS, "needs_review": []},
        ]
        root, stage_dir = self.build("1", nightly=nightly_doc(runs=runs, last_green=SHA))
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertEqual(errors, [])
        self.assertFalse((root / "docs" / "gates" / "1-verdicts.json").exists())

    def test_skip_night_on_another_commit_is_red(self):
        runs = [
            {"run": 9001, "commit": SHA, "skip": False,
             "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
             "needs_review": []},
            {"run": 9000, "commit": OTHER, "skip": True, "jobs": {}, "needs_review": []},
        ]
        root, stage_dir = self.build("1", nightly=nightly_doc(runs=runs, last_green=SHA))
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertTrue(any("9000" in e and "skip" in e for e in errors), errors)

    def test_stage4_requires_six_walk_audits_and_stage1_does_not(self):
        linux = sum_doc(files=WALK_FILES[:5])
        audit = audit_doc({"linux": linux, "macos": sum_doc(), "windows": sum_doc()})
        root, stage_dir = self.build("4", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "4", audit)
        self.assertIn("no audit from test_walk.py", "\n".join(errors))
        linux = sum_doc(files=WALK_FILES)
        audit = audit_doc({"linux": linux, "macos": sum_doc(), "windows": sum_doc()})
        root, stage_dir = self.build("4", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "4", audit)
        self.assertEqual(errors, [])
        audit = audit_doc()
        root, stage_dir = self.build("1", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        self.assertEqual(errors, [])

    def test_stage4_walk_job_missing_after_due_needs_verdict(self):
        run = {
            "run": 9001,
            "commit": SHA,
            "skip": False,
            "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
            "needs_review": [],
        }
        audit = audit_doc({"linux": sum_doc(files=WALK_FILES), "macos": sum_doc(), "windows": sum_doc()})
        root, stage_dir = self.build("4", audit=audit, nightly=nightly_doc(runs=[run]))
        errors, _lines = self.errors(root, stage_dir, "4", audit)
        self.assertTrue(any("walk" in e for e in errors), errors)
        old = dict(run, walk_due=False)
        root, stage_dir = self.build("4", audit=audit, nightly=nightly_doc(runs=[old]))
        errors, _lines = self.errors(root, stage_dir, "4", audit)
        self.assertEqual(errors, [])
        red = dict(run, jobs=dict(run["jobs"], walk="failure"))
        root, stage_dir = self.build("4", audit=audit, nightly=nightly_doc(runs=[red]))
        errors, _lines = self.errors(root, stage_dir, "4", audit)
        self.assertTrue(any("walk" in e for e in errors), errors)
        verdicts = verdicts_doc(nightly={"9001": {"commit": SHA, "fixed_by": FIX, "green_run": 9002}})
        green = dict(red, run=9002, jobs=dict(red["jobs"], walk="success"))
        nightly = nightly_doc(runs=[red, green], last_green=SHA)
        root, stage_dir = self.build("4", audit=audit, nightly=nightly, verdicts=verdicts)
        errors, _lines = self.errors(root, stage_dir, "4", audit)
        self.assertEqual(errors, [])

    def test_audit_sum_requires_each_system_directory_and_reports_empty(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "evals").mkdir()
            (root / "evals" / "audit.py").write_text(
                "import argparse, json, pathlib, sys\n"
                "p = argparse.ArgumentParser()\n"
                "p.add_argument('--sum')\n"
                "p.add_argument('--json', action='store_true')\n"
                "a = p.parse_args()\n"
                "d = pathlib.Path(a.sum)\n"
                "files = list(d.glob('*.json')) if d.is_dir() else []\n"
                "if not files:\n"
                "    print('no audits in %s' % a.sum, file=sys.stderr)\n"
                "    sys.exit(1)\n"
                "doc = {str(i): {'bad': 0, 'of': 1, 'who': []} for i in range(1, 13)}\n"
                "doc['needs_review'] = []\n"
                "doc['files'] = [f.name for f in files]\n"
                "print(json.dumps(doc))\n",
                encoding="utf-8",
            )
            base = root / "target" / "audit" / "1"
            (base / "linux").mkdir(parents=True)
            (base / "linux" / "a.json").write_text("{}\n", encoding="utf-8")
            (base / "macos").mkdir()
            (base / "macos" / "a.json").write_text("{}\n", encoding="utf-8")
            doc, errors = mod.sum_systems(root, "1", SHA, base)
            self.assertTrue(any("windows" in e for e in errors), errors)
            self.assertNotIn("windows", doc)
            (base / "linux").joinpath("a.json").unlink()
            doc, errors = mod.sum_systems(root, "1", SHA, base)
            self.assertTrue(any("linux" in e and "no audits" in e for e in errors), errors)

    def test_nightly_command_gh_failure_exits_one_without_partial_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()
            subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", "commit",
                            "--allow-empty", "-m", "base"], cwd=root, check=True, capture_output=True)
            base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                                  capture_output=True, text=True).stdout.strip()
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", "commit",
                            "--allow-empty", "-m", "candidate"], cwd=root, check=True, capture_output=True)
            cand = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                                  capture_output=True, text=True).stdout.strip()
            fake = pathlib.Path(tmp) / "bin"
            fake.mkdir()
            called = pathlib.Path(tmp) / "gh-called"
            gh = fake / "gh"
            gh.write_text("#!/bin/sh\nprintf called > " + str(called) + "\necho 'gh failed' >&2\nexit 1\n",
                          encoding="utf-8")
            gh.chmod(0o755)
            env = dict(os.environ, PATH=str(fake) + os.pathsep + os.environ.get("PATH", ""),
                       GH_REPO="owner/repo", GITHUB_REPOSITORY="owner/repo", GH_TOKEN="tok")
            out = root / "nightly.json"
            proc = subprocess.run(
                [sys.executable, "-I", str(TOOLS / "gate.py"), "nightly", "--stage", "1",
                 "--root", str(root), "--commit", cand, "--from", base, "--out", str(out)],
                cwd=root, env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertTrue(called.exists(), "fake gh was not called")
            self.assertFalse(out.exists())
            leftovers = [p.name for p in root.iterdir() if p.name.startswith("nightly")]
            self.assertEqual(leftovers, [])

    def test_nightly_command_writes_the_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()
            subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", "commit",
                            "--allow-empty", "-m", "base"], cwd=root, check=True, capture_output=True)
            base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                                  capture_output=True, text=True).stdout.strip()
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", "commit",
                            "--allow-empty", "-m", "candidate"], cwd=root, check=True, capture_output=True)
            cand = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                                  capture_output=True, text=True).stdout.strip()
            fake = pathlib.Path(tmp) / "bin"
            fake.mkdir()
            gh = fake / "gh"
            gh.write_text(
                "#!/usr/bin/env python3\n"
                "import json, sys\n"
                "ep = sys.argv[2] if len(sys.argv) > 2 else ''\n"
                "if '/actions/workflows/nightly.yml/runs' in ep:\n"
                "    print(json.dumps({'workflow_runs': [{'id': 9001, 'head_sha': %r, 'status': 'completed',\n"
                "        'conclusion': 'success', 'created_at': '2026-12-28T02:00:00Z'}]}))\n"
                "elif '/actions/runs/9001/jobs' in ep:\n"
                "    print(json.dumps({'total_count': 1, 'jobs': [{'name': 'explore', 'conclusion': 'success'}]}))\n"
                "elif '/actions/runs/9001/artifacts' in ep:\n"
                "    print(json.dumps({'artifacts': [\n"
                "        {'id': 1, 'name': 'nightly-audit-ubuntu-24.04'},\n"
                "        {'id': 2, 'name': 'nightly-audit-macos-15'},\n"
                "        {'id': 3, 'name': 'nightly-audit-windows-2025'}]}))\n"
                "elif '/actions/artifacts/' in ep:\n"
                "    import io, zipfile, sys\n"
                "    b = io.BytesIO()\n"
                "    with zipfile.ZipFile(b, 'w') as z:\n"
                "        z.writestr('a.json', json.dumps({'needs_review': []}))\n"
                "    sys.stdout.buffer.write(b.getvalue())\n"
                "else:\n"
                "    print('{}')\n" % cand,
                encoding="utf-8",
            )
            gh.chmod(0o755)
            env = dict(os.environ, PATH=str(fake) + os.pathsep + os.environ.get("PATH", ""),
                       GH_REPO="owner/repo", GITHUB_REPOSITORY="owner/repo", GH_TOKEN="tok")
            out = root / "nightly.json"
            proc = subprocess.run(
                [sys.executable, "-I", str(TOOLS / "gate.py"), "nightly", "--stage", "1",
                 "--root", str(root), "--commit", cand, "--from", base, "--out", str(out)],
                cwd=root, env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(doc.get("commit"), cand)
            self.assertEqual(doc.get("from"), base)
            self.assertEqual(len(doc.get("runs", [])), 1)
            self.assertEqual(doc["runs"][0].get("run"), 9001)

    def test_gate_step4_red_when_gate_audit_missing_or_broken(self):
        import runpy
        for mode in ("missing", "broken"):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp) / "repo"
                (root / ".github" / "workflows").mkdir(parents=True)
                (root / ".github" / "workflows" / "manual.yml").write_text(
                    "jobs:\n  nightly-list:\n    runs-on: ubuntu-24.04\n", encoding="utf-8")
                (root / "tools").mkdir()
                for _p in TOOLS.glob("gate*.py"):
                    if _p.name != "gate_audit.py": (root / "tools" / _p.name).write_bytes(_p.read_bytes())
                if mode == "broken":
                    (root / "tools" / "gate_audit.py").write_text("def broken(:\n", encoding="utf-8")
                stage_dir = root / "target" / "gate" / "1"
                stage_dir.mkdir(parents=True)
                meta = {"commit": SHA, "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:01:00Z",
                        "exit_code": 0, "raw": "step4-audit.raw.log"}
                (stage_dir / "step4-audit.meta.json").write_text(json.dumps(meta), encoding="utf-8")
                legacy = {str(i): 0 for i in range(1, 13)}
                legacy.update({"bad": 0, "of": 0, "who": [], "ok": True})
                (stage_dir / "step4-audit.raw.log").write_text(sqlite_dump := json.dumps(legacy), encoding="utf-8")
                with unittest.mock.patch.dict(sys.modules), unittest.mock.patch.object(sys, "path", list(sys.path)):
                    [sys.modules.pop(_m, None) for _m in list(sys.modules) if _m.startswith("gate_")]
                    mod = runpy.run_path(str(root / "tools" / "gate.py"))
                    docs, errors = {}, []
                    ctx = {"docs": docs, "errors": errors}
                    mod["_ev_step4"](stage_dir, SHA, ctx)
                joined = "\n".join(msg for _, msg in errors)
                self.assertIn("gate_audit.py", joined, (mode, errors))
                self.assertEqual(docs["audit.json"][0]["result"], "fail", (mode, docs))

    def test_drill_audit_missing_is_red(self):
        root, stage_dir = self.build("1", drill=False)
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertIn("no audit from the drill", "\n".join(errors), errors)

    def test_drill_audit_needs_review_needs_verdict(self):
        item = review_item("drill-1.json#1", "POST", "/orders", 450)
        audit = audit_doc({"linux": sum_doc([item]), "macos": sum_doc(), "windows": sum_doc()})
        root, stage_dir = self.build("1", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        self.assertIn("linux/drill-1.json#1", "\n".join(errors), errors)

    def test_drill_audit_benign_verdict_passes(self):
        item = review_item("drill-1.json#1", "POST", "/orders", 450)
        audit = audit_doc({"linux": sum_doc([item]), "macos": sum_doc(), "windows": sum_doc()})
        verdicts = verdicts_doc(needs_review={
            "linux/drill-1.json#1": {"commit": SHA, "item": item, "verdict": "没问题"},
        })
        root, stage_dir = self.build("1", audit=audit, verdicts=verdicts)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        self.assertEqual(errors, [], errors)

    def test_manual_drill_step_has_audit_env_and_artifact(self):
        manual = (TOOLS.parent / ".github/workflows/manual.yml").read_text(encoding="utf-8")
        block = manual.split("      - name: step 2 extension drill", 1)[1]
        block = block.split("      - name: step 3 usability gate", 1)[0]
        self.assertIn("OA_AUDIT_DIR: ${{ github.workspace }}/target/audit/${{ inputs.batch }}/linux", block)
        self.assertIn("gate-${{ inputs.batch }}-audit-drill", block)
        self.assertIn('path: "target/audit/${{ inputs.batch }}"', block)

    def test_manual_and_nightly_workflows_are_wired(self):
        manual = (TOOLS.parent / ".github/workflows/manual.yml").read_text(encoding="utf-8")
        nightly = (TOOLS.parent / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        self.assertIn("  nightly-list:\n", manual)
        self.assertIn("tools/gate.py nightly --stage", manual)
        self.assertIn('name: "gate-${{ inputs.batch }}-step4-nightly"', manual)
        self.assertIn("needs: [batch-systems, batch-cheap, batch-mutants]", manual)
        self.assertIn("needs: [batch-systems, nightly-list]", manual)
        self.assertIn("step 4 audit by system", manual)
        self.assertIn("tools/gate.py audit-systems --stage", manual)
        self.assertNotIn("download nightly manifest", manual)
        self.assertIn("OA_AUDIT_DIR:", nightly)
        self.assertIn("actions/upload-artifact", nightly)
        explore = nightly.split("  explore:\n", 1)[1].split("  a1-live:", 1)[0]
        self.assertNotIn("if:", explore)
        self.assertLess(explore.index("three-system full suite"), explore.index("upload audits"))
        self.assertLess(explore.index("upload audits"), explore.index("doc tests"))

    def test_audit_systems_includes_real_files_and_real_layout_fallback(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "evals").mkdir()
            (root / "evals" / "audit.py").write_text(
                "import argparse, json, pathlib, sys\n"
                "p = argparse.ArgumentParser()\n"
                "p.add_argument('--sum')\n"
                "p.add_argument('--json', action='store_true')\n"
                "a = p.parse_args()\n"
                "d = pathlib.Path(a.sum)\n"
                "if not d.is_dir() or not any(d.iterdir()):\n"
                "    print('no audits in %s' % a.sum, file=sys.stderr)\n"
                "    sys.exit(1)\n"
                "doc = {str(i): {'bad': 0, 'of': 1, 'who': []} for i in range(1, 13)}\n"
                "doc['needs_review'] = []\n"
                "print(json.dumps(doc))\n",
                encoding="utf-8",
            )
            base = root / "target" / "audit" / "4"
            for name in ("linux", "macos", "windows"):
                (base / name).mkdir(parents=True)
                (base / name / "a.json").write_text("{}\n", encoding="utf-8")
            for name in WALK_FILES:
                (base / "linux" / name).write_text("{}\n", encoding="utf-8")
            (base / "linux" / "drill-1.json").write_text('{"from": "drill"}\n', encoding="utf-8")
            doc, errors = mod.sum_systems(root, "4", SHA, base)
            self.assertEqual(errors, [], errors)
            self.assertIn("drill-1.json", doc["linux"].get("files", []))
            self.assertIn(WALK_FILES[0], doc["linux"].get("files", []))
            stage_dir = root / "target" / "gate" / "4"
            errors = mod.audit_doc_errors(doc, "4", SHA, stage_dir)
            self.assertEqual(errors, [], errors)
            plain = audit_doc()
            errors = mod.audit_doc_errors(plain, "4", SHA, stage_dir)
            self.assertEqual(errors, [], errors)

    def test_nightly_stage_before_four_ignores_walk_job_failure(self):
        for stage in ("1", "2A", "2B", "3"):
            with self.subTest(stage=stage):
                run = {
                    "run": 9001,
                    "commit": SHA,
                    "skip": False,
                    "jobs": {"scenarios": "success", "crash": "success",
                             "faults": "success", "walk": "failure"},
                    "needs_review": [],
                }
                root, stage_dir = self.build(stage, nightly=nightly_doc(runs=[run]))
                errors, _lines = self.errors(root, stage_dir, stage)
                self.assertFalse(any("walk" in e for e in errors), errors)
                self.assertEqual(errors, [], errors)

    def test_build_nightly_sets_walk_due_from_p15_s20_commit(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()

            def g(*a):
                return subprocess.run(
                    ["git", "-c", "user.name=t", "-c", "user.email=t", *a],
                    cwd=root, check=True, capture_output=True, text=True).stdout.strip()

            g("init", "-b", "main")
            g("commit", "--allow-empty", "-m", "base")
            base = g("rev-parse", "HEAD")
            g("commit", "--allow-empty", "-m", "old")
            old = g("rev-parse", "HEAD")
            g("commit", "--allow-empty", "-m", "[P15-S20] walk job")
            g("commit", "--allow-empty", "-m", "candidate")
            cand = g("rev-parse", "HEAD")
            runs = {"workflow_runs": [
                {"id": 9001, "head_sha": old, "created_at": "2026-12-27T02:00:00Z",
                 "conclusion": "success"},
                {"id": 9002, "head_sha": cand, "created_at": "2026-12-28T02:00:00Z",
                 "conclusion": "success"},
            ]}
            jobs = {"total_count": 3, "jobs": [
                {"name": "scenarios", "conclusion": "success"},
                {"name": "crash", "conclusion": "success"},
                {"name": "faults", "conclusion": "success"},
            ]}
            orig = mod._gh_json
            orig_bytes = mod._gh_bytes
            z = io.BytesIO()
            with zipfile.ZipFile(z, "w") as archive:
                archive.writestr("a.json", json.dumps({"needs_review": []}))
            artifacts = {"artifacts": [
                {"id": 1, "name": "nightly-audit-ubuntu-24.04"},
                {"id": 2, "name": "nightly-audit-macos-15"},
                {"id": 3, "name": "nightly-audit-windows-2025"}]}

            def fake(root_arg, repo, endpoint, timeout=60):
                if endpoint.startswith("actions/workflows/nightly.yml/runs"):
                    return runs, ""
                if endpoint.startswith("actions/runs/9001/jobs") or endpoint.startswith("actions/runs/9002/jobs"):
                    return jobs, ""
                if "/artifacts" in endpoint:
                    return artifacts, ""
                return None, "unexpected endpoint " + endpoint

            mod._gh_json = fake
            mod._gh_bytes = lambda *a, **k: (z.getvalue(), "")
            try:
                doc, err = mod.build_nightly(root, "4", cand, base, "owner/repo")
            finally:
                mod._gh_json, mod._gh_bytes = orig, orig_bytes
            self.assertEqual(err, "")
            rows = {r["run"]: r for r in doc["runs"]}
            self.assertFalse(rows[9001]["walk_due"])
            self.assertTrue(rows[9002]["walk_due"])
            errors, _ = mod.nightly_errors(doc, {}, "4", cand)
            joined = "\n".join(errors)
            self.assertIn("9002", joined)
            self.assertIn("walk", joined)
            self.assertNotIn("9001", joined)

    def test_gh_malformed_jobs_artifacts_and_zip_are_errors(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            orig_json, orig_bytes = mod._gh_json, mod._gh_bytes
            try:
                mod._gh_json = lambda *a, **k: ({}, "")
                jobs, err = mod._run_jobs(root, "o/r", 9001)
                self.assertIsNone(jobs)
                self.assertIn("jobs", err)
                reviews, err = mod._run_reviews(root, "o/r", 9001)
                self.assertIsNone(reviews)
                self.assertIn("artifacts", err)
                mod._gh_json = lambda *a, **k: (
                    {"artifacts": [{"id": 7, "name": "nightly-audit-linux"}]}, "")
                mod._gh_bytes = lambda *a, **k: (b"not a zip", "")
                reviews, err = mod._run_reviews(root, "o/r", 9001)
                self.assertIsNone(reviews)
                self.assertIn("zip", err.lower())
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w") as z:
                    z.writestr("bad.json", "{")
                mod._gh_bytes = lambda *a, **k: (buf.getvalue(), "")
                reviews, err = mod._run_reviews(root, "o/r", 9001)
                self.assertIsNone(reviews)
                self.assertIn("bad.json", err)
            finally:
                mod._gh_json, mod._gh_bytes = orig_json, orig_bytes

    def test_nightly_missing_tracked_jobs_are_red(self):
        for jobs, missing in (({}, ["scenarios", "crash", "faults"]),
                              ({"scenarios": "success"}, ["crash", "faults"])):
            with self.subTest(jobs=jobs):
                run = {"run": 9001, "commit": SHA, "skip": False,
                       "jobs": jobs, "needs_review": []}
                root, stage_dir = self.build("1", nightly=nightly_doc(runs=[run], last_green=""))
                errors, _lines = self.errors(root, stage_dir, "1")
                joined = "\n".join(errors)
                for job in missing:
                    self.assertIn(f"9001 {job}", joined)

    def test_last_green_is_recomputed_and_mismatch_is_red(self):
        run = {"run": 9001, "commit": SHA, "skip": False,
               "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
               "needs_review": []}
        skip = {"run": 9000, "commit": OTHER, "skip": True, "jobs": {}, "needs_review": []}
        root, stage_dir = self.build("1", nightly=nightly_doc(runs=[run, skip], last_green=OTHER))
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertTrue(any("last_green" in e for e in errors), errors)
        missing = nightly_doc(runs=[run], last_green="")
        del missing["last_green"]
        root, stage_dir = self.build("1", nightly=missing)
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertTrue(any("last_green" in e for e in errors), errors)

    def test_audit_top_level_errors_are_red(self):
        audit = audit_doc()
        audit["errors"] = ["audit: linux: audit failed to run: boom"]
        root, stage_dir = self.build("1", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        joined = "\n".join(errors)
        self.assertIn("audit failed to run", joined)
        self.assertIn("boom", joined)
        audit = audit_doc({"linux": sum_doc(), "macos": sum_doc()})
        audit["errors"] = ["audit: windows: audit failed to run: boom"]
        root, stage_dir = self.build("1", audit=audit)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        joined = "\n".join(errors)
        self.assertIn("audit failed to run", joined)
        self.assertIn("boom", joined)
        self.assertIn("windows", joined)

    def test_verdicts_missing_top_commit_is_red(self):
        item = review_item()
        audit = audit_doc({"linux": sum_doc([item]), "macos": sum_doc(), "windows": sum_doc()})
        verdicts = {"needs_review": {
            "linux/s1#1": {"commit": SHA, "item": item, "verdict": "没问题"},
        }}
        root, stage_dir = self.build("1", audit=audit, verdicts=verdicts)
        errors, _lines = self.errors(root, stage_dir, "1", audit)
        joined = "\n".join(errors)
        self.assertIn("commit", joined)
        self.assertIn("needs a verdict", joined)

    def test_batch1_base_is_earliest_p15_d03_commit_and_missing_is_red(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()

            def g(*a):
                return subprocess.run(
                    ["git", "-c", "user.name=t", "-c", "user.email=t", *a],
                    cwd=root, check=True, capture_output=True, text=True).stdout.strip()

            g("init", "-b", "main")
            g("commit", "--allow-empty", "-m", "v012")
            g("tag", "v0.1.2")
            g("commit", "--allow-empty", "-m", "first")
            g("commit", "--allow-empty", "-m", "[P15-D03] first nightly jobs")
            first = g("rev-parse", "HEAD")
            g("commit", "--allow-empty", "-m", "[P15-D03] second")
            g("commit", "--allow-empty", "-m", "cand")
            cand = g("rev-parse", "HEAD")
            self.assertEqual(mod._base_commit(root, "1"), first)
            doc, err = mod.build_nightly(root, "2A", cand, "", "owner/repo")
            self.assertIsNone(doc)
            self.assertTrue(err)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()

            def g2(*a):
                return subprocess.run(
                    ["git", "-c", "user.name=t", "-c", "user.email=t", *a],
                    cwd=root, check=True, capture_output=True, text=True).stdout.strip()

            g2("init", "-b", "main")
            g2("commit", "--allow-empty", "-m", "[P15-S20] only walk")
            g2("commit", "--allow-empty", "-m", "cand")
            cand = g2("rev-parse", "HEAD")
            self.assertEqual(mod._base_commit(root, "1"), "")
            doc, err = mod.build_nightly(root, "1", cand, "", "owner/repo")
            self.assertIsNone(doc)
            self.assertIn("[P15-D03]", err)
            self.assertIn("main", err)

    def test_nightly_skip_compares_previous_green_not_final(self):
        jobs = {"scenarios": "success", "crash": "success", "faults": "success"}
        runs = [
            {"run": 9001, "commit": SHA, "skip": False, "jobs": jobs, "needs_review": []},
            {"run": 9002, "commit": SHA, "skip": True, "jobs": SKIP_JOBS, "needs_review": []},
            {"run": 9003, "commit": OTHER, "skip": False, "jobs": jobs, "needs_review": []},
        ]
        nightly = nightly_doc(commit=OTHER, runs=runs, last_green=OTHER)
        root, stage_dir = self.build("1", nightly=nightly, candidate=OTHER)
        errors, _lines = self.errors(root, stage_dir, "1", candidate=OTHER)
        self.assertEqual(errors, [], errors)

    def test_nightly_skip_type_and_needs_review_checked_for_all_runs(self):
        green = {"scenarios": "success", "crash": "success", "faults": "success"}
        good = {"run": 9001, "commit": SHA, "skip": False, "jobs": green, "needs_review": []}
        bad_skip = {"run": 9002, "commit": SHA, "skip": "false",
                    "jobs": {"scenarios": "failure", "crash": "failure", "faults": "failure"},
                    "needs_review": []}
        root, stage_dir = self.build("1", nightly=nightly_doc(runs=[good, bad_skip]))
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertIn("skip is missing or not a boolean", "\n".join(errors))
        missing = {"run": 9003, "commit": SHA, "skip": True, "jobs": SKIP_JOBS}
        root, stage_dir = self.build("1", nightly=nightly_doc(runs=[missing], last_green=""))
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertIn("needs_review", "\n".join(errors))

    def test_gate_step4_keeps_top_errors_when_all_systems_failed(self):
        import runpy
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            (root / "tools").mkdir(parents=True)
            for _p in TOOLS.glob("gate*.py"): (root / "tools" / _p.name).write_bytes(_p.read_bytes())
            stage_dir = root / "target" / "gate" / "1"
            stage_dir.mkdir(parents=True)
            meta = {"commit": SHA, "start": "2026-12-28T00:00:00Z",
                    "end": "2026-12-28T00:01:00Z", "exit_code": 1,
                    "raw": "step4-audit.raw.log"}
            (stage_dir / "step4-audit.meta.json").write_text(json.dumps(meta), encoding="utf-8")
            raw = {"commit": SHA, "errors": [
                "audit: linux: audit failed to run: boom",
                "audit: macos: no result (/x)"]}
            (stage_dir / "step4-audit.raw.log").write_text(json.dumps(raw), encoding="utf-8")
            with unittest.mock.patch.dict(sys.modules), unittest.mock.patch.object(sys, "path", list(sys.path)):
                [sys.modules.pop(_m, None) for _m in list(sys.modules) if _m.startswith("gate_")]
                mod = runpy.run_path(str(root / "tools" / "gate.py"))
                docs, errors = {}, []
                mod["_ev_step4"](stage_dir, SHA, {"docs": docs, "errors": errors})
            joined = "\n".join(msg for _, msg in errors)
            self.assertIn("boom", joined)
            self.assertIn("audit failed to run", joined)
            self.assertEqual(docs["audit.json"][0]["result"], "fail")

    def test_fetch_runs_rejects_bad_head_sha(self):
        mod = load_audit_tool()
        orig = mod._gh_json
        mod._gh_json = lambda *a, **k: ({"workflow_runs": [
            {"id": 9001, "head_sha": "not-a-sha", "created_at": "2026-12-28T02:00:00Z",
             "conclusion": "failure"}]}, "")
        try:
            runs, err = mod._fetch_runs(pathlib.Path("."), "o/r")
        finally:
            mod._gh_json = orig
        self.assertIsNone(runs)
        self.assertIn("9001", err)
        self.assertIn("bad head_sha", err)

    def test_nightly_manifest_fields_are_checked(self):
        base = nightly_doc()
        cases = [("commit missing", lambda d: d.pop("commit"), "commit is missing"),
            ("commit bad", lambda d: d.__setitem__("commit", "xyz"), "not a commit id"),
            ("from missing", lambda d: d.pop("from"), "from is missing"),
            ("from bad", lambda d: d.__setitem__("from", "xyz"), "from is missing or not a commit id"),
            ("last_green bad", lambda d: d.__setitem__("last_green", "xyz"), "last_green is missing"),
            ("runs not list", lambda d: d.__setitem__("runs", "x"), "runs is missing or not a list"),
            ("runs empty", lambda d: d.__setitem__("runs", []), "runs is empty"),
            ("row not object", lambda d: d.__setitem__("runs", [1]), "run row 1 is not an object"),
            ("id missing", lambda d: d["runs"][0].pop("run"), "has no id"),
            ("id zero", lambda d: d["runs"][0].__setitem__("run", 0), "has bad id"),
            ("id bool", lambda d: d["runs"][0].__setitem__("run", True), "has bad id"),
            ("id string", lambda d: d["runs"][0].__setitem__("run", "9001"), "has bad id"),
            ("commit missing", lambda d: d["runs"][0].pop("commit"), "commit is missing or not a commit id"),
            ("commit bad", lambda d: d["runs"][0].__setitem__("commit", "xyz"), "run 9001 commit is missing"),
            ("jobs missing", lambda d: d["runs"][0].pop("jobs"), "jobs is missing or not an object"),
            ("job bad value", lambda d: d["runs"][0]["jobs"].__setitem__("scenarios", 7), "bad conclusion"),
            ("job null", lambda d: d["runs"][0]["jobs"].__setitem__("crash", None), "job crash: bad conclusion"),
            ("jobs bad row", lambda d: d["runs"][0].__setitem__("jobs", [{"name": 7}]), "bad job row 1"),
            ("walk_due bad", lambda d: d["runs"][0].__setitem__("walk_due", "false"), "walk_due is not a boolean"),
            ("created_at bad", lambda d: d["runs"][0].__setitem__("created_at", "yesterday"),
             "created_at is not a timestamp"),
            ("conclusion bad", lambda d: d["runs"][0].__setitem__("conclusion", "banana"),
             "conclusion is not a run conclusion"),
            ("conclusion null", lambda d: d["runs"][0].__setitem__("conclusion", None),
             "conclusion is not a run conclusion"),
            ("review not object", lambda d: d["runs"][0].__setitem__("needs_review", [1]),
             "needs_review item 1 is not an object"),
            ("review id missing", lambda d: d["runs"][0].__setitem__("needs_review",
             [{"system": "linux"}]), "needs_review item 1: bad id"),
            ("review system missing", lambda d: d["runs"][0].__setitem__("needs_review",
             [{"id": "s1#1"}]), "needs_review item 1: bad system"),
            ("review request bad", lambda d: d["runs"][0].__setitem__("needs_review",
             [{"id": "s1#1", "system": "linux", "request": "x"}]), "request is not an object"),
            ("review request null", lambda d: d["runs"][0].__setitem__("needs_review",
             [{"id": "s1#1", "system": "linux", "request": None}]), "request is not an object"),
            ("review method bad", lambda d: d["runs"][0].__setitem__("needs_review",
             [{"id": "s1#1", "system": "linux", "request": {"method": 7}}]), "bad request method"),
            ("review at bad", lambda d: d["runs"][0].__setitem__("needs_review",
             [{"id": "s1#1", "system": "linux", "request": {"at_ms": -1}}]), "bad request at_ms"),
            ("review time bad", lambda d: d["runs"][0].__setitem__("needs_review",
             [{"id": "s1#1", "system": "linux", "request": {"time": []}}]), "bad request time"),
        ]
        for label, mutate, want in cases:
            with self.subTest(label=label):
                doc = copy.deepcopy(base)
                mutate(doc)
                root, stage_dir = self.build("1", nightly=doc)
                errors, _lines = self.errors(root, stage_dir, "1")
                joined = "\n".join(errors)
                self.assertIn(want, joined, (label, errors))
        item = dict(review_item("s1#1"), system="linux")
        doc = nightly_doc(runs=[{"run": 9001, "commit": SHA, "skip": False,
                                  "jobs": {"scenarios": "success", "crash": "success",
                                           "faults": "success"}, "needs_review": [item]}])
        verdicts = verdicts_doc(needs_review={
            "9001/linux/s1#1": {"commit": SHA, "item": review_item("s1#1"), "verdict": "ok"}})
        root, stage_dir = self.build("1", nightly=doc, verdicts=verdicts)
        errors, _lines = self.errors(root, stage_dir, "1")
        self.assertEqual(errors, [], errors)

    def test_gh_run_fields_are_checked(self):
        mod = load_audit_tool()
        real_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(TOOLS.parent), text=True).strip()
        base = {"id": 9001, "head_sha": real_sha, "created_at": "2026-12-28T02:00:00Z",
                "updated_at": "2026-12-28T02:01:00Z", "conclusion": "success", "status": "completed"}
        cases = [("id missing", lambda r: (r.pop("id"), r.pop("run_number", None)), "has no id"),
            ("id zero", lambda r: r.__setitem__("id", 0), "has bad id"),
            ("id bool", lambda r: r.__setitem__("id", True), "has bad id"),
            ("id string", lambda r: r.__setitem__("id", "9001"), "has bad id"),
            ("head_sha missing", lambda r: r.pop("head_sha"), "has no head_sha"),
            ("head_sha int", lambda r: r.__setitem__("head_sha", 7), "bad head_sha"),
            ("head_sha bad fmt", lambda r: r.__setitem__("head_sha", "not-a-sha"), "bad head_sha"),
            ("head_sha unknown", lambda r: r.__setitem__("head_sha", "d" * 40), "bad head_sha"),
            ("created_at missing", lambda r: r.pop("created_at"), "bad created_at"),
            ("created_at bad", lambda r: r.__setitem__("created_at", "yesterday"), "bad created_at"),
            ("updated_at bad", lambda r: r.__setitem__("updated_at", 7), "bad updated_at"),
            ("conclusion missing", lambda r: r.pop("conclusion"), "bad conclusion"),
            ("conclusion bad", lambda r: r.__setitem__("conclusion", "banana"), "bad conclusion"),
            ("conclusion type", lambda r: r.__setitem__("conclusion", 7), "bad conclusion"),
            ("status bad", lambda r: r.__setitem__("status", "sleeping"), "bad status"),
        ]
        orig = mod._gh_json
        try:
            for label, mutate, want in cases:
                with self.subTest(label=label):
                    row = copy.deepcopy(base)
                    mutate(row)
                    mod._gh_json = lambda *a, **k: ({"workflow_runs": [row]}, "")
                    runs, err = mod._fetch_runs(TOOLS.parent, "o/r")
                    self.assertIsNone(runs, label)
                    self.assertIn(want, err or "", (label, err))
            row = dict(base, conclusion=None)
            mod._gh_json = lambda *a, **k: ({"workflow_runs": [row]}, "")
            runs, err = mod._fetch_runs(TOOLS.parent, "o/r")
            self.assertEqual(err, "", runs)
            self.assertEqual(len(runs or []), 1)
        finally:
            mod._gh_json = orig

    def test_gh_jobs_artifacts_and_artifact_items_are_checked(self):
        mod = load_audit_tool()
        orig_json, orig_bytes = mod._gh_json, mod._gh_bytes
        job_cases = [("name int", {"name": 7, "conclusion": "success"}, "bad job row 1"),
            ("name blank", {"name": " ", "conclusion": "success"}, "bad job row 1"),
            ("conclusion type", {"name": "scenarios", "conclusion": 7}, "bad conclusion"),
            ("conclusion unknown", {"name": "scenarios", "conclusion": "banana"}, "bad conclusion"),
            ("conclusion empty", {"name": "scenarios", "conclusion": ""}, "bad conclusion"),
            ("status type", {"name": "scenarios", "conclusion": None, "status": 7}, "bad status"),
            ("status unknown", {"name": "scenarios", "conclusion": None, "status": "sleeping"}, "bad status"),
            ("status with conclusion", {"name": "scenarios", "conclusion": "success", "status": 7}, "bad status"),
            ("status null", {"name": "scenarios", "conclusion": "success", "status": None}, "bad status"),
        ]
        try:
            for label, row, want in job_cases:
                with self.subTest(job=label):
                    mod._gh_json = lambda *a, **k: ({"total_count": 1, "jobs": [row]}, "")
                    jobs, err = mod._run_jobs(TOOLS.parent, "o/r", 9001)
                    self.assertIsNone(jobs, label)
                    self.assertIn(want, err or "", (label, err))
            mod._gh_json = lambda *a, **k: ({"total_count": 1, "jobs": [
                {"name": "scenarios", "conclusion": None, "status": "in_progress"}]}, "")
            jobs, err = mod._run_jobs(TOOLS.parent, "o/r", 9001)
            self.assertEqual(err, "")
            self.assertEqual(jobs.get("scenarios"), "in_progress")
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("a.json", json.dumps({"needs_review": []}))
            mod._gh_bytes = lambda *a, **k: (buf.getvalue(), "")
            for label, aid, want in (("zero", 0, "bad id"), ("negative", -1, "bad id"),
                                     ("bool", True, "bad id"), ("string", "7", "bad id"),
                                     ("non-audit", "bad", "bad id")):
                with self.subTest(artifact=label):
                    mod._gh_json = lambda *a, **k: ({"artifacts": [{"id": aid, "name": "nightly-audit-linux"}]}, "")
                    reviews, err = mod._run_reviews(TOOLS.parent, "o/r", 9001)
                    self.assertIsNone(reviews, label)
                    self.assertIn(want, err or "", (label, err))
            mod._gh_json = lambda *a, **k: ({"artifacts": [{"id": "bad", "name": "nightly-junit"}]}, "")
            reviews, err = mod._run_reviews(TOOLS.parent, "o/r", 9001)
            self.assertIsNone(reviews)
            self.assertIn("bad id", err or "")
            def zip_doc(doc):
                b = io.BytesIO()
                with zipfile.ZipFile(b, "w") as z:
                    z.writestr("a.json", json.dumps(doc))
                return b.getvalue()
            base_item = {"id": "a.json#1", "system": "linux", "request": review_item()["request"]}
            for label, item, want in (("id missing", {"system": "linux"}, "bad id"),
                ("id int", dict(base_item, id=7), "bad id"),
                ("system bad", dict(base_item, system="solaris"), "bad system"),
                ("system null", dict(base_item, system=None), "bad system"),
                ("request bad", dict(base_item, request="x"), "request is not an object"),
                ("request null", dict(base_item, request=None), "request is not an object"),
                ("method bad", dict(base_item, request={"method": 7}), "bad request method"),
                ("at bad", dict(base_item, request={"at_ms": -1}), "bad request at_ms"),
                ("time bad", dict(base_item, request={"time": []}), "bad request time"),
            ):
                with self.subTest(item=label):
                    items, err = mod._collect_artifact_reviews(
                        zip_doc({"needs_review": [item]}), "nightly-audit-linux", "7")
                    self.assertIsNone(items, label)
                    self.assertIn(want, err or "", (label, err))
            items, err = mod._collect_artifact_reviews(
                zip_doc({"needs_review": [base_item]}), "nightly-audit-linux", "7")
            self.assertEqual(err, "", items)
            self.assertEqual(items[0]["system"], "linux")
        finally:
            mod._gh_json, mod._gh_bytes = orig_json, orig_bytes

    def test_gate_stage_cli_reports_nightly_schema_errors(self):
        for label, mutate, want in (
            ("top from", lambda d: d.__setitem__("from", "xyz"), "from is missing or not a commit id"),
            ("row created", lambda d: d["runs"][0].__setitem__("created_at", "yesterday"),
             "run 9001 created_at is not a timestamp"),
        ):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp) / "repo"
                (root / "tools").mkdir(parents=True)
                for _p in TOOLS.glob("gate*.py"):
                    (root / "tools" / _p.name).write_bytes(_p.read_bytes())
                stage_dir = root / "target" / "gate" / "1"
                stage_dir.mkdir(parents=True)
                write_json(stage_dir / "candidate.json", {"commit": SHA})
                write_json(stage_dir / "audit" / "linux" / "drill-1.json", DRILL_DOC)
                raw = audit_doc()
                write_json(stage_dir / "audit.json", raw)
                meta = {"commit": SHA, "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:01:00Z", "exit_code": 0,
                        "raw": "step4-audit.raw.log"}
                write_json(stage_dir / "step4-audit.meta.json", meta)
                (stage_dir / "step4-audit.raw.log").write_text(json.dumps(raw), encoding="utf-8")
                nightly = nightly_doc()
                mutate(nightly)
                write_json(stage_dir / "nightly.json", nightly)
                proc = subprocess.run([sys.executable, "-I", str(root / "tools" / "gate.py"), "--stage", "1",
                     "--root", str(root)], cwd=root, capture_output=True, text=True)
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertIn("step 4: nightly.json: " + want, (proc.stdout + proc.stderr))

    def test_skip_bad_commit_does_not_crash(self):
        for value in (None, 123, True, {}):
            run = {"run": 9002, "commit": value, "skip": True, "jobs": {}, "needs_review": []}
            root, stage_dir = self.build("1", nightly=nightly_doc(runs=[run], last_green=SHA))
            errors, _ = self.errors(root, stage_dir, "1")
            self.assertIn("commit is missing or not a commit id", "\n".join(errors), (value, errors))


if __name__ == "__main__":
    unittest.main()
