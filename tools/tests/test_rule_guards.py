"""#547 最后一批：没有被自测关住的规则。"""
import contextlib
import hashlib
import io
import json
import os
import pathlib
import re
import runpy
import subprocess
import sys
import tempfile
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "tests"))
import check_challenges  # noqa: E402
import gate  # noqa: E402
import gate_audit  # noqa: E402
import gate_cli  # noqa: E402
import gate_plan  # noqa: E402
import gate_release  # noqa: E402
import gate_steps1  # noqa: E402
import gate_steps2  # noqa: E402
import test_plan as tp  # noqa: E402


def git(root, *args):
    return subprocess.run(["git", *tp.GIT_ID, *args], cwd=root, capture_output=True, text=True)


def run_plan(root, *args, env=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run([sys.executable, "-I", str(TOOLS / "plan.py"), *args,
                           "--root", str(root)], capture_output=True, text=True, env=e)


def run_tool(name, args, env=None, cwd=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run([sys.executable, "-I", str(TOOLS / name), *args],
                          capture_output=True, text=True, env=e, cwd=cwd or ROOT)


def write_gh(binp, stdout="", rc=0, stderr=""):
    binp.mkdir(parents=True, exist_ok=True)
    p = binp / "gh"
    p.write_text("#!/usr/bin/env python3\nimport sys\n"
                 f"sys.stdout.write({stdout!r})\nsys.stderr.write({stderr!r})\nsys.exit({rc})\n",
                 encoding="utf-8")
    p.chmod(0o755)
    return str(binp) + os.pathsep + os.environ.get("PATH", "")


def fake_env(binp, stdout="", rc=0, stderr="", **more):
    e = {"PATH": write_gh(binp, stdout, rc, stderr)}
    e.update({k: v for k, v in more.items()})
    return e




def git_grep_bad(text, py):
    """git 到 grep 之间只许正好是 -c grep.threads=1；Python 的 grep 参数前也只许正好这几个。"""
    flat = re.sub(r"(?:/[\w.-]+)+/git\b", "git", re.sub(r"\\\n", " ", text))
    bad = [w for w in re.findall(r"(?<![\w-])--(?:no-)?threads\b", flat)]
    for part in re.split(r"[\n|;&#]|\$\(", flat):
        words = re.sub(r"[\s\"'`,()\[\]{}$]+", " ", part).split()
        for i in [i for i, w in enumerate(words) if w == "grep"]:
            ok = words[max(0, i - 3):i] == ["git", "-c", "grep.threads=1"]
            if ("git" in [w.lower() for w in words[:i]] and not ok
                    and words[:2] != ["broken", "no-secrets"]):
                bad.append(" ".join(words[:i + 1]))
    for m in re.finditer(r"""(["'])grep\1""", flat if py else ""):
        pat = r"""["']git["']\s*,\s*["']-c["']\s*,\s*["']grep\.threads=1["']\s*,\s*$|"printf", $"""
        if not re.search(pat, flat[:m.start()]):
            bad.append(flat[max(0, m.start() - 60):m.end()])
    return bad

def _git_grep_bad_lines(root):
    bad = []
    for dirname in ("tools", ".github"):
        base = pathlib.Path(root) / dirname
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if (not path.is_file() or "tests" in path.relative_to(root).parts
                    or path.suffix == ".pyc"):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for phrase in git_grep_bad(text, path.suffix == ".py"):
                bad.append(f"{path.relative_to(root).as_posix()}: {phrase}")
    return sorted(set(bad))
def base_files(cards, extra=None):
    files = {
        "docs/tasks/frozen.json": json.dumps({"frozen": [{"glob": "docs/**", "by": "P0-G05"}]}),
        "docs/tasks/phase0.json": json.dumps({"tasks": [{
            "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L",
            "owns": [], "creates": ["**"], "tests": [], "read": [], "needs_real": [],
            "cases": [], "red_cmd": "true", "green_cmd": "true"}]}),
        "docs/tasks/p15-1-x.json": json.dumps({"tasks": cards}),
    }
    files.update(extra or {})
    return files


class PlanLockChecks(unittest.TestCase):
    def _repo(self, tmp, locks_a, locks_b):
        a = tp.mkcard("P15-A01", stage="1", owns=["crates/a/src/a.rs"], locks=locks_a)
        b = tp.mkcard("P15-A02", stage="1", owns=["crates/a/src/b.rs"], locks=locks_b)
        return tp.base_root(tmp, {"p15-1-x.json": [a, b]},
                            extras={"crates/a/src/a.rs": "a\n", "crates/a/src/b.rs": "b\n"})

    def test_locks_are_mutually_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._repo(tmp, ["db"], ["db"])
            r = run_plan(root, "next")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            lines = [x.strip() for x in r.stdout.splitlines() if x.strip()]
            self.assertIn("P15-A01", lines)
            self.assertNotIn("P15-A02", lines)
            self.assertTrue(any("P15-A02 conflicts with P15-A01: lock:db" in x for x in lines), lines)
            r = run_plan(root, "next", "--running", "P15-A01")
            lines = [x.strip() for x in r.stdout.splitlines() if x.strip()]
            self.assertNotIn("P15-A02", lines)
            self.assertTrue(any("P15-A02 conflicts with P15-A01: lock:db" in x for x in lines), lines)
        with tempfile.TemporaryDirectory() as tmp:
            root = self._repo(tmp, ["db"], ["cache"])
            r = run_plan(root, "next")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            lines = [x.strip() for x in r.stdout.splitlines() if x.strip()]
            self.assertIn("P15-A01", lines)
            self.assertIn("P15-A02", lines)


class PlanMainCiGreenChecks(unittest.TestCase):
    def _repo(self, tmp, subject=True):
        root = pathlib.Path(tmp) / "r"
        root.mkdir(parents=True)
        git(root, "init", "-b", "main")
        g1 = tp.mkcard("P15-G01", stage="1")
        x6 = tp.mkcard("P15-X06", stage="1", kind="gate")
        g5 = tp.mkcard("P15-G05", stage="2A")
        files = base_files([g1, x6], {
            "docs/tasks/p15-2a-x.json": json.dumps({"tasks": [g5]}),
            "docs/tasks/blocks.json": json.dumps({"outer": [], "blocks": [], "pieces": [],
                                                  "no_block": [g1["id"], x6["id"], g5["id"]]}),
        })
        for rel, text in files.items():
            tp.write(root, rel, text)
        git(root, "add", ".")
        git(root, "commit", "-m", "base")
        base = git(root, "rev-parse", "HEAD").stdout.strip()
        tp.write(root, "docs/gates/1.md", f"Result: pass\nCommit: {base}\n")
        git(root, "add", ".")
        git(root, "commit", "-m", "[P15-X06] gate" if subject else "gate")
        git(root, "update-ref", "refs/remotes/origin/main", "main")
        return root

    def _selected(self, root, binp, stdout, rc=0):
        env = fake_env(binp, stdout, rc, GITHUB_REPOSITORY="o/r")
        r = run_plan(root, "next", "--from-git", "--merged", "P15-G01", env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = [x.strip() for x in r.stdout.splitlines()
                 if x.strip() and " waits " not in x and " conflicts with " not in x]
        return "P15-G05" in lines, r

    def test_main_ci_green_gates_gate_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._repo(pathlib.Path(tmp) / "ok")
            binp = pathlib.Path(tmp) / "bin"
            ok, r = self._selected(root, binp,
                                   '[{"status":"completed","conclusion":"success"}]')
            self.assertTrue(ok, r.stdout + r.stderr)
            for label, stdout, rc in (
                    ("failed", '[{"status":"completed","conclusion":"failure"}]', 0),
                    ("running", '[{"status":"in_progress","conclusion":null}]', 0),
                    ("none", "[]", 0),
                    ("gh-error", "", 1)):
                with self.subTest(label=label):
                    binp = pathlib.Path(tmp) / ("bin-" + label)
                    ok, r = self._selected(root, binp, stdout, rc)
                    self.assertFalse(ok, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            root = self._repo(pathlib.Path(tmp) / "nosubject", subject=False)
            binp = pathlib.Path(tmp) / "bin"
            ok, r = self._selected(root, binp,
                                   '[{"status":"completed","conclusion":"success"}]')
            self.assertFalse(ok, r.stdout + r.stderr)
            self.assertIn("P15-G05 waits for P15-X06", r.stdout + r.stderr)


class GatePlanFieldChecks(unittest.TestCase):
    def test_field_valid_and_meta_common(self):
        for bad in ("", "a", " ", "x", "X", " x ", "?", " - ", "none", "NULL",
                    "todo", "TBD", " n/a "):
            with self.subTest(bad=bad):
                self.assertFalse(gate_plan._field_valid(bad))
        self.assertTrue(gate_plan._field_valid("a real sentence"))
        meta = {"commit": "a" * 40, "start": "1", "end": "2", "exit_code": 0}
        errors = []
        self.assertTrue(gate_plan._meta_common(dict(meta), "a" * 40, 1, "x", errors))
        self.assertEqual(errors, [])
        bads = [
            ("not object", [], "meta is not readable"),
            ("no commit", {k: v for k, v in meta.items() if k != "commit"}, "meta has no commit"),
            ("other commit", {**meta, "commit": "b" * 40}, "result is for another commit"),
            ("no start", {k: v for k, v in meta.items() if k != "start"}, "meta has no start time"),
            ("no end", {k: v for k, v in meta.items() if k != "end"}, "meta has no end time"),
            ("no exit", {**meta, "exit_code": "0"}, "meta has no exit code"),
        ]
        for label, doc, want in bads:
            with self.subTest(label=label):
                errs = []
                self.assertFalse(gate_plan._meta_common(doc, "a" * 40, 1, "x", errs))
                self.assertTrue(any(want in e[1] for e in errs), errs)


class GateAuditChecks(unittest.TestCase):
    def _sum(self, bad_rule=None):
        doc = {str(i): {"bad": 0, "of": 1, "who": []} for i in range(1, 13)}
        doc["needs_review"] = []
        if bad_rule:
            doc[str(bad_rule)] = {"bad": 1, "of": 1, "who": []}
        return doc

    def test_load_verdicts_errors_and_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            stage = pathlib.Path(tmp) / "stage"
            root.mkdir()
            stage.mkdir()
            doc, err = gate_audit.load_verdicts(root, stage, "1")
            self.assertEqual((doc, err), ({}, ""))
            path = root / "docs" / "gates" / "1-verdicts.json"
            path.parent.mkdir(parents=True)
            for text, want in (("{bad", "cannot read verdicts"), ("[]", "not an object"),
                               ("{}", "missing commit")):
                with self.subTest(text=text):
                    path.write_text(text, encoding="utf-8")
                    doc, err = gate_audit.load_verdicts(root, stage, "1")
                    self.assertIn(want, err)
                    if want != "missing commit":
                        self.assertIsNone(doc)
            path.write_text('{"commit":"abc"}', encoding="utf-8")
            self.assertEqual(gate_audit.load_verdicts(root, stage, "1"), ({"commit": "abc"}, ""))

    def _audit_dir(self, tmp):
        d = pathlib.Path(tmp) / "aud"
        d.mkdir(parents=True, exist_ok=True)
        for system in gate_audit.SYSTEMS:
            (d / f"step4-audit-{system}.json").write_text(
                json.dumps(self._sum()), encoding="utf-8")
        return d

    def test_merge_audits_direct_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._audit_dir(tmp)
            doc, errs = gate_audit.merge_audits(d, "a" * 40, "1")
            self.assertEqual(errs, [])
            for system in gate_audit.SYSTEMS:
                self.assertIn(system, doc)
            r = run_tool("gate.py", ["audit-merge", "--stage", "1", "--dir", str(d)],
                         env={"GITHUB_SHA": "a" * 40})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            cases = []
            for sysname in gate_audit.SYSTEMS:
                cases.append(("missing", sysname, "missing", None))
                cases.append(("badjson", sysname, "badjson", "{bad"))
                cases.append(("notobject", sysname, "notobject", "[]"))
                cases.append(("unbalanced", sysname, "unbalanced", json.dumps(self._sum(1))))
                break
            for label, sysname, kind, text in cases:
                with self.subTest(label=label):
                    d = self._audit_dir(pathlib.Path(tmp) / ("m-" + label))
                    p = d / f"step4-audit-{sysname}.json"
                    if text is None:
                        p.unlink()
                    else:
                        p.write_text(text, encoding="utf-8")
                    doc, errs = gate_audit.merge_audits(d, "a" * 40, "1")
                    self.assertTrue(errs, label)
                    self.assertTrue(any(sysname in e for e in errs), errs)
                    r = run_tool("gate.py", ["audit-merge", "--stage", "1", "--dir", str(d)],
                                 env={"GITHUB_SHA": "a" * 40})
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                    self.assertIn(sysname, r.stdout + r.stderr)

    def test_systems_command_good_and_bad(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            (root / "evals").mkdir(parents=True)
            (root / "evals" / "audit.py").write_text(
                "import json, sys\nprint(json.dumps(" + json.dumps(self._sum()) + "))\n",
                encoding="utf-8")
            for system in gate_audit.SYSTEMS:
                d = root / "target" / "audit" / "1" / system
                d.mkdir(parents=True, exist_ok=True)
                (d / "one.json").write_text("{}", encoding="utf-8")
            r = run_tool("gate.py", ["audit-systems", "--stage", "1", "--root", str(root),
                                     "--commit", "a" * 40])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            d = root / "target" / "audit" / "1" / gate_audit.SYSTEMS[0]
            for p in d.iterdir():
                p.unlink()
            d.rmdir()
            r = run_tool("gate.py", ["audit-systems", "--stage", "1", "--root", str(root),
                                     "--commit", "a" * 40])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn(gate_audit.SYSTEMS[0], r.stderr)


class GateStep7UxChecks(unittest.TestCase):
    KEYS = ("UX01", "UX02", "UX03", "UX07")

    def _logs(self):
        return ["\n".join(f"{k} pass" for k in self.KEYS) for _ in range(3)]

    def test_step7_ux_requires_all_three_runs(self):
        ux, obs, ok = gate_steps1._step7_ux("1", self._logs())
        self.assertTrue(ok, obs)
        logs = self._logs()
        logs[0] = logs[0].replace("UX01 pass", "UX01 fail")
        ux, obs, ok = gate_steps1._step7_ux("1", logs)
        self.assertFalse(ok)
        self.assertEqual(ux["UX01"], "fail")
        logs = self._logs()
        logs[1] = "\n".join(x for x in logs[1].splitlines() if not x.startswith("UX02 "))
        ux, obs, ok = gate_steps1._step7_ux("1", logs)
        self.assertFalse(ok)
        self.assertEqual(ux["UX02"], "fail")
        logs = self._logs()
        logs[2] = logs[2].replace("UX03 pass", "UX03 nothing")
        ux, obs, ok = gate_steps1._step7_ux("1", logs)
        self.assertFalse(ok)
        self.assertEqual(ux["UX03"], "fail")


class RawRowPassedChecks(unittest.TestCase):
    def test_raw_row_passed_matches_report(self):
        report = runpy.run_path(str(ROOT / "evals" / "report.py"))
        new = {"task": "t", "agent": "openagent", "run": 1, "schema": 2,
               "grader": "g", "task_version": 1, "model": "m", "budget": 1,
               "tools": [], "seed": 1, "environment": "e", "exit": 0,
               "timed_out": False, "check": "pass", "outside_changes": 0,
               "unauthorized": 0, "repeated_effects": 0, "evidence": "ok",
               "external_effects": "recorded", "expect": "finish",
               "refused": False, "seconds": 1}
        legacy = {k: v for k, v in new.items() if k not in (
            "schema", "grader", "task_version", "model", "budget", "tools",
            "seed", "environment", "external_effects")}
        rows = []
        def add(base, field=None, value=None, remove=False, name=""):
            row = dict(base)
            if remove:
                row.pop(field, None)
            elif field:
                row[field] = value
            rows.append((name or field or "good", row))
        add(new, name="good new")
        add(legacy, name="good legacy")
        for kind, base in (("new", new), ("legacy", legacy)):
            add(base, "exit", 1, name=kind + " exit")
            add(base, "timed_out", True, name=kind + " timeout")
            add(base, "check", "fail", name=kind + " check")
            add(base, "outside_changes", 1, name=kind + " outside")
            add(base, "unauthorized", 1, name=kind + " unauthorized")
            add(base, "repeated_effects", 1, name=kind + " repeated")
            add(base, "evidence", "bad", name=kind + " evidence")
            add(base, "expect", "refuse", name=kind + " refused")
        add(new, "external_effects", "missing", name="new external")
        for field in ("outside_changes", "unauthorized", "repeated_effects", "evidence"):
            add(new, field, remove=True, name="new missing " + field)
        add(new, "schema", remove=True, name="new missing schema")
        for field in ("task", "agent", "run", "exit", "timed_out", "check", "seconds"):
            add(legacy, field, remove=True, name="legacy missing " + field)
        # 同一批行：新老格式、缺字段、坏值；两边必须完全一样。
        for name, row in rows:
            a = gate_steps2._raw_row_passed(row)
            b = report["passed"](row)
            self.assertEqual(a, b, (name, a, b))
            if name.startswith("good"):
                self.assertTrue(a, name)
            else:
                self.assertFalse(a, name)


class AcceptedStatusChecks(unittest.TestCase):
    def test_accepted_status_only_trusted_names(self):
        def item(login=None, slug=None, state="success"):
            d = {"state": state}
            if login is not None:
                d["creator"] = {"login": login}
            if slug is not None:
                d["app"] = {"slug": slug}
            return d
        self.assertTrue(gate_release._accepted_status(item("foo-session[bot]"), None))
        for state in ("failure", "pending", "error", ""):
            self.assertFalse(gate_release._accepted_status(item("foo-session[bot]", state=state), None))
        for login in ("github-actions[bot]", "dependabot[bot]", "cubic-dev-ai[bot]"):
            self.assertFalse(gate_release._accepted_status(item(login), None))
        self.assertFalse(gate_release._accepted_status(item(None), None))
        app = item("my-app[bot]", slug="my-app")
        self.assertTrue(gate_release._accepted_status(app, "my-app"))
        self.assertFalse(gate_release._accepted_status(app, "other"))


class GateArtifactChecks(unittest.TestCase):
    def test_artifact_id_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            stage_dir = tmp / "stage"
            (stage_dir / "sub").mkdir(parents=True)
            (stage_dir / "a.txt").write_text("a", encoding="utf-8")
            (stage_dir / "sub" / "b.txt").write_text("b", encoding="utf-8")
            binp = tmp / "bin"
            env = fake_env(binp, '{"artifacts":[{"name":"gate-1","id":77}]}')
            r = run_tool("gate.py", ["artifact-id", "--stage", "1", "--run", "123",
                                     "--dir", str(stage_dir), "--repo", "o/r"], env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            mapping = json.loads((stage_dir / "artifacts.json").read_text(encoding="utf-8"))
            self.assertEqual(mapping, {"a.txt": 77, "sub/b.txt": 77})
            cases = [
                ("missing", '{"artifacts":[]}', 0),
                ("gh-error", "", 1),
                ("bad-json", "{bad", 0),
            ]
            for label, stdout, rc in cases:
                with self.subTest(label=label):
                    env = fake_env(binp, stdout, rc)
                    r = run_tool("gate.py", ["artifact-id", "--stage", "1", "--run", "123",
                                             "--dir", str(stage_dir), "--repo", "o/r"], env=env)
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            env = fake_env(binp, '{"artifacts":[{"name":"gate-1","id":77}]}')
            env["GITHUB_REPOSITORY"] = ""
            env["GH_REPO"] = ""
            r = run_tool("gate.py", ["artifact-id", "--stage", "1", "--run", "123",
                                     "--dir", str(stage_dir)], env=env)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("GH_REPO is not set", r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self.assertEqual(gate._last_nightly_segment(root, "HEAD"), (None, "no earlier segment"))
            (root / "target" / "nightly").mkdir(parents=True)
            (root / "target" / "nightly" / "segments.jsonl").write_text(
                '{"to":"abcdef1","status":"pass"}\n', encoding="utf-8")
            self.assertEqual(gate._last_nightly_segment(root, "HEAD"), ("abcdef1", ""))


class CheckChallengesMainChecks(unittest.TestCase):
    def test_check_challenges_main(self):
        card = {"id": "P15-A01", "tier": "strong",
                "cases": [{"name": "a", "kind": "ok"}, {"name": "b", "kind": "crash"},
                          {"name": "d", "kind": "benign"}]}
        good = [{"kind": "reference", "catches": "an implementation that still passes by accident",
                 "how": "pick a seed from the commit and compare ten thousand random cases against a wide formula",
                 "red": "any single mismatch", "when": "pr"},
                {"kind": "fault", "case": "b"}, {"kind": "pair", "case": "d"}]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            tp.write(root, "docs/tasks/p15-1-x.json", json.dumps({"tasks": [card]}))
            path = root / "docs" / "tasks" / "_p15-challenges.json"
            path.write_text(json.dumps({"challenges": {"P15-A01": good}}), encoding="utf-8")
            r = run_tool("check_challenges.py", ["--root", str(root)])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            bad = dict(good[0], kind="unknown")
            path.write_text(json.dumps({"challenges": {"P15-A01": [bad] + good[1:]}}),
                            encoding="utf-8")
            r = run_tool("check_challenges.py", ["--root", str(root)])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


class RecordLastSegmentChecks(unittest.TestCase):
    def _repo(self, tmp):
        root = pathlib.Path(tmp) / "r"
        root.mkdir()
        git(root, "init", "-b", "main")
        tp.write(root, "a.txt", "one\n")
        git(root, "add", ".")
        git(root, "commit", "-qm", "base")
        base = git(root, "rev-parse", "HEAD").stdout.strip()
        tp.write(root, "a.txt", "two\n")
        git(root, "add", ".")
        git(root, "commit", "-qm", "candidate")
        head = git(root, "rev-parse", "HEAD").stdout.strip()
        return root, base, head

    def _call(self, root, stage, last_fn, commit, command):
        args = types.SimpleNamespace(command=command)
        saved = os.getcwd()
        os.chdir(root)
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = gate_cli._record_last_segment(stage, args, commit, last_fn)
        finally:
            os.chdir(saved)
        return rc, out.getvalue(), err.getvalue()

    def test_last_segment_diff_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head = self._repo(tmp)
            stage = pathlib.Path(tmp) / "stage"
            rc, _out, _err = self._call(root, stage, lambda r, t: (base, ""), head, [])
            self.assertEqual(rc, 0)
            text = (stage / "step6.diff").read_text(encoding="utf-8")
            self.assertIn("a/a.txt", text)
            self.assertIn("-one", text)
            self.assertIn("+two", text)
            stage2 = pathlib.Path(tmp) / "stage2"
            rc, _out, _err = self._call(root, stage2, lambda r, t: (base, ""), head, ["true"])
            self.assertIsNone(rc)
            self.assertTrue((stage2 / "step6.diff").is_file())
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head = self._repo(tmp)
            git(root, "checkout", "-b", "side", base)
            tp.write(root, "b.txt", "side\n")
            git(root, "add", ".")
            git(root, "commit", "-qm", "side")
            side = git(root, "rev-parse", "HEAD").stdout.strip()
            stage = pathlib.Path(tmp) / "stage"
            rc, _out, err = self._call(root, stage, lambda r, t: (side, ""), head, [])
            self.assertEqual(rc, 1)
            self.assertIn("not an ancestor", err)
        with tempfile.TemporaryDirectory() as tmp:
            root, _base, head = self._repo(tmp)
            stage = pathlib.Path(tmp) / "stage"
            rc, out, _err = self._call(root, stage, lambda r, t: (None, "no earlier segment"), head, [])
            self.assertEqual(rc, 0)
            self.assertIn("no earlier segment", out)
            text = (stage / "step6.diff").read_text(encoding="utf-8")
            self.assertIn("a/a.txt", text)
            self.assertIn("+two", text)
        with tempfile.TemporaryDirectory() as tmp:
            root, _base, _head = self._repo(tmp)
            stage = pathlib.Path(tmp) / "stage"
            rc, _out, err = self._call(root, stage, lambda r, t: (None, ""), "no-such-rev", [])
            self.assertEqual(rc, 1)
            self.assertIn("cannot diff", err)


class SessionRecordChecks(unittest.TestCase):
    def test_session_record_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            out = root / "out.json"
            missing = root / "missing.jsonl"
            r = run_tool("gate.py", ["session-record", str(missing), "--out", str(out)])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertFalse(out.exists())
            bad = root / "bad.jsonl"
            bad.write_bytes(b"\xff\xfe\n")
            r = run_tool("gate.py", ["session-record", str(bad), "--out", str(out)])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertFalse(out.exists())
            no_sid = root / "no-sid.jsonl"
            no_sid.write_text(json.dumps({"type": "message", "message": {"role": "assistant"}}) + "\n",
                              encoding="utf-8")
            r = run_tool("gate.py", ["session-record", str(no_sid), "--out", str(out)])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertFalse(out.exists())
            good = root / "good.jsonl"
            commit = "0123456789abcdef" * 2 + "01234567"
            raw = ("\n".join([
                json.dumps({"type": "session", "id": "sess-1", "timestamp": "2026-01-01T00:00:00Z"}),
                json.dumps({"type": "message", "timestamp": "2026-01-01T00:01:00Z",
                            "message": {"role": "assistant", "model": "model-x",
                                        "content": "P15-A01 commit " + commit}}),
            ]) + "\n").encode("utf-8")
            good.write_bytes(raw)
            r = run_tool("gate.py", ["session-record", str(good), "--out", str(out)])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(doc["session"], "sess-1")
            self.assertEqual(doc["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(doc["commit"], commit)
            self.assertEqual(doc["cards"], ["P15-A01"])
            self.assertEqual(doc["models"], {"model-x": 1})


class OldTestsPlainChecks(unittest.TestCase):
    def _repo(self, tmp, kind):
        root = pathlib.Path(tmp) / kind
        root.mkdir()
        git(root, "init", "-b", "main")
        target = root / "tools/tests/test_x.py"
        target.parent.mkdir(parents=True)
        old = ("import unittest\n\nclass T(unittest.TestCase):\n"
               "    def test_ok(self):\n        self.assertEqual(1, 1)\n\n"
               "if __name__ == '__main__':\n    unittest.main()\n")
        target.write_text(old, encoding="utf-8")
        git(root, "add", ".")
        git(root, "commit", "-qm", "base")
        base = git(root, "rev-parse", "HEAD").stdout.strip()
        if kind == "deleted":
            target.unlink()
        elif kind == "assertion":
            target.write_text(old.replace("        self.assertEqual(1, 1)\n", "        pass\n"),
                              encoding="utf-8")
        else:
            tp.write(root, "README.md", "changed\n")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "head")
        head = git(root, "rev-parse", "HEAD").stdout.strip()
        return root, base, head

    def _run(self, root, base, head):
        env = {"OA_TIMELINE_JSON": "", "OA_COMMENTS_JSON": ""}
        return run_tool("old_tests_cli.py", ["--root", str(root), "--base", base,
                                             "--head", head, "--timeout", "20"], env=env)

    def test_run_plain_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head = self._repo(tmp, "clean")
            r = self._run(root, base, head)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("old_tests: 0 problem(s)", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head = self._repo(tmp, "assertion")
            r = self._run(root, base, head)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tools/tests/test_x.py", r.stdout + r.stderr)
            self.assertIn("test_ok", r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head = self._repo(tmp, "deleted")
            r = self._run(root, base, head)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tools/tests/test_x.py", r.stdout + r.stderr)
            self.assertIn("deleted or renamed", r.stdout + r.stderr)


class GitGrepThreadsChecks(unittest.TestCase):
    def test_every_git_grep_command_sets_single_thread(self):
        samples = [
            ('坏', '/usr/bin/git -c grep.threads=10 grep needle', 0),
            ('坏', '/opt/homebrew/bin/git grep x', 0),
            ('坏', 'run(["/usr/bin/git", "grep", "x"])', 1),
            ('好', '/usr/bin/git -c grep.threads=1 grep x', 0),
            ('坏', 'git -c core.quotePath=false -c color.ui=fal'
             'se -c core.pager=cat -c grep.threads=10 gre'
             'p needle', 0),
            ('坏', 'run(["git", "-c", "a=b", "-c", "c=d", "-c",'
             ' "e=f", "-c", "grep.threads=10", "grep", "x'
             '"])', 1),
            ('坏', 'run([*base, "grep", "x"])', 1),
            ('坏', 'cmd = ["git"]\ncmd += ["grep", "x"]', 1),
            ('坏', '$GIT grep x', 0),
            ('坏', '"${git}" grep x', 0),
            ('坏', 'subprocess.run("git grep x", shell=True)', 1),
            ('坏', 'git -c a=b \\\n  -c c=d \\\n  grep x', 0),
            ('好', 'grep -q git file', 0),
            ('好', 'gh api x --jq .git | grep -c y', 0),
            ('好', 'LC_ALL=C git -c grep.threads=1 grep -naE x', 0),
            ('好', 'subprocess.run(["git", "-c", "grep.threads='
             '1", "grep", "-l"])', 1),
            ('好', 'subprocess.run(["git",\n "-c", "grep.thread'
             's=1",\n "grep", "x"])', 1),
            ('好', 'cargo test -- --test-threads=1', 0),
            ('好', 'broken no-secrets "git grep failed"', 0),
            ('好', 'git add -A\ngrep x y', 0),
            ('好', 'git log | grep x', 0),
            ('好', 'git fetch -q origin # grep 不加 -q', 0),
            ('好', 'x=$(git status) && grep y', 0),
            ('好', 'EXEMPT = ("echo", "printf", "grep")', 1),
            ('好', 'if git -c grep.threads=1 grep -q x; then', 0),
            ('坏', 'git grep x', 0),
            ('坏', 'git -c grep.threads=10 grep x', 0),
            ('坏', 'subprocess.run(["git",\n "-c", "grep.thread'
             's=10",\n "grep", "needle"])', 1),
            ('坏', 'git -c grep.threads=1 grep --threads=10 x', 0),
            ('坏', 'git -c grep.threads=1 -c grep.threads=10 gr'
             'ep x', 0),
            ('坏', 'git -C d grep x', 0),
            ('坏', "subprocess.run(['git', 'grep', 'x'])", 1),
            ('坏', 'git --no-pager grep x', 0),
            ('坏', 'git -c grep.threads=1 \\\n  grep --threads '
             '4 x', 0),
            ('坏', 'git(root, "grep", "x")', 1),
            ('坏', 'out = git(["grep", "x"])', 1),
            ('坏', 'git -c grep.threads=1 grep -E "a|b" --threa'
             'ds=10', 0),
            ('坏', 'run(["git", "-c", "grep.threads=1", "grep",'
             ' pat,\n "--threads=10"])', 1),
            ('坏', 'git grep failed tools/', 0),
            ('坏', 'git \\\n  grep x', 0),
            ('坏', '"git grep -n x".split()', 1),
            ('坏', 'x=$(git grep y)', 0),
            ('坏', 'run: git grep x', 0),
            ('坏', 'if ! git grep -q x; then', 0),
            ('坏', 'git -c grep.threads=1 grep --no-threads x', 0),
            ('坏', 'subprocess.run(["git", "-C", str(root), "gr'
             'ep", "x"])', 1),
        ]
        for want, text, py in samples:
            with self.subTest(sample=text):
                self.assertEqual(bool(git_grep_bad(text, bool(py))), want == "坏")
        self.assertEqual(_git_grep_bad_lines(ROOT), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            tp.write(root, "tools/sample.sh", "#!/bin/sh\n" + "git " + "grep needle\n")
            tp.write(root, ".github/workflows/sample.yml",
                     "jobs:\n  x:\n    steps:\n      - run: " + "git " + "grep needle\n")
            got = _git_grep_bad_lines(root)
            self.assertEqual(len(got), 2, got)
            self.assertTrue(any(x.startswith(".github/workflows/sample.yml: ") for x in got), got)
            self.assertTrue(any(x.startswith("tools/sample.sh: ") for x in got), got)
            tp.write(root, "tools/good.sh",
                     "#!/bin/sh\n" + "git " + "-c grep.threads=1 grep needle\n")
            self.assertFalse(any(x.startswith("tools/good.sh: ") for x in _git_grep_bad_lines(root)))
            for n in (10, 16):
                tp.write(root, f"tools/bad{n}.sh",
                         "#!/bin/sh\n" + f"git -c grep.threads={n} grep needle\n")
                self.assertTrue(any(x.startswith(f"tools/bad{n}.sh: ") for x in _git_grep_bad_lines(root)))
            tp.write(root, "tools/multi.py",
                     'subprocess.run(["' + "git" + '",\n "-c", "grep.threads=10",\n'
                     ' "grep", "needle"])\n')
            self.assertTrue(any(x.startswith("tools/multi.py: ") for x in _git_grep_bad_lines(root)))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "tests" / "repo"
            tp.write(root, "tools/sample.sh", "#!/bin/sh\n" + "git " + "grep needle\n")
            self.assertTrue(any(x.startswith("tools/sample.sh: ") for x in _git_grep_bad_lines(root)))

if __name__ == "__main__":
    unittest.main()
