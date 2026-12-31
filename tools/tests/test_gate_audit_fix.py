import copy
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest.mock

TOOLS = pathlib.Path(__file__).resolve().parent.parent
SHA = "a" * 40
OTHER = "b" * 40
FIX = "c" * 40


def load_audit_tool():
    import importlib.util
    p = TOOLS / "gate_audit.py"
    spec = importlib.util.spec_from_file_location("gate_audit_fix_under_test", str(p))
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


def green_jobs():
    return {"scenarios": "success", "crash": "success", "faults": "success"}


def skip_jobs():
    return {"scenarios": "skipped", "crash": "skipped", "faults": "skipped"}


def nightly_doc(runs, commit=SHA, last_green=None):
    return {"commit": commit, "from": OTHER,
            "last_green": commit if last_green is None else last_green, "runs": runs}


class GateAuditFixChecks(unittest.TestCase):
    def test_nightly_verdict_green_run_shape_and_later_green_run(self):
        red = {"run": 9001, "commit": SHA, "skip": False,
               "jobs": {"scenarios": "failure", "crash": "success", "faults": "success"},
               "needs_review": []}
        green = {"run": 9002, "commit": SHA, "skip": False, "jobs": green_jobs(), "needs_review": []}
        mod = load_audit_tool()
        good = {"9001": {"commit": SHA, "fixed_by": FIX, "green_run": 9002}}
        errors, lines = mod.nightly_errors(nightly_doc([red, green]), {"commit": SHA, "nightly": good}, "1", SHA)
        self.assertEqual(errors, [], errors)
        self.assertTrue(any("9002" in line for line in lines), lines)
        for verdict in (
            {"commit": SHA, "fixed_by": FIX, "green_run": "banana"},
            {"commit": SHA, "fixed_by": FIX, "green_run": True},
            {"commit": SHA, "fixed_by": FIX, "green_run": 0},
            {"commit": SHA, "fixed_by": "not-a-commit", "green_run": 9002},
            {"commit": SHA, "reason": True, "green_run": 9002},
            {"commit": SHA, "reason": ["test scaffold"], "green_run": 9002},
        ):
            with self.subTest(verdict=verdict):
                errs, _ = mod.nightly_errors(nightly_doc([red, green]),
                                             {"commit": SHA, "nightly": {"9001": verdict}}, "1", SHA)
                self.assertTrue(any("9001" in e and "scenarios" in e for e in errs), errs)
        early = {"run": 9000, "commit": SHA, "skip": False, "jobs": green_jobs(), "needs_review": []}
        for runs, last_green, verdict in (
            ([red], "", {"commit": SHA, "fixed_by": FIX, "green_run": 9002}),
            ([early, red, green], SHA, {"commit": SHA, "fixed_by": FIX, "green_run": 9000}),
            ([red, dict(green, jobs={"scenarios": "success", "crash": "failure", "faults": "success"})],
             "", {"commit": SHA, "fixed_by": FIX, "green_run": 9002}),
        ):
            with self.subTest(verdict=verdict, runs=[r["run"] for r in runs]):
                errs, _ = mod.nightly_errors(nightly_doc(runs, last_green=last_green),
                                             {"commit": SHA, "nightly": {"9001": verdict}}, "1", SHA)
                self.assertTrue(any("9001" in e and "scenarios" in e for e in errs), errs)
        no_reason = mod.nightly_errors(nightly_doc([red, green]), {"commit": SHA, "nightly": {}}, "1", SHA)[0]
        self.assertTrue(any("9001" in e and "scenarios" in e for e in no_reason), no_reason)
        scaffold = {"commit": SHA, "reason": "test scaffold", "green_run": 9002}
        text = mod.nightly_errors(nightly_doc([red, green]),
                                  {"commit": SHA, "nightly": {"9001": scaffold}}, "1", SHA)
        self.assertEqual(text[0], [], text)

    def test_sum_requires_bad_of_who_and_nonneg_of(self):
        mod = load_audit_tool()
        doc = sum_doc()
        del doc["1"]["of"]
        errs = mod._sum_errors("linux", doc)
        self.assertTrue(any("1" in e for e in errs), errs)
        doc = sum_doc()
        doc["2"]["of"] = -5
        errs = mod._sum_errors("linux", doc)
        self.assertTrue(any("2" in e and "of" in e for e in errs), errs)
        doc = sum_doc()
        doc["3"]["of"] = None
        self.assertEqual(mod._sum_errors("linux", doc), [])
        doc = sum_doc()
        del doc["4"]["who"]
        errs = mod._sum_errors("linux", doc)
        self.assertTrue(any("4" in e for e in errs), errs)
        doc = sum_doc()
        doc["5"]["of"] = True
        errs = mod._sum_errors("linux", doc)
        self.assertTrue(any("5" in e for e in errs), errs)

    def test_drill_marker_real_names_and_gate_only_reads_from(self):
        mod = load_audit_tool()
        names = ["flow_from_a_file_runs-g1-1.json", "acp_agent_from_one_file-g1-1.json",
                 "own_channel_receives_and_answers-g1-1.json"]
        for name in names:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                stage_dir = root / "target" / "gate" / "1"
                stage_dir.mkdir(parents=True)
                write_json(stage_dir / "audit" / "linux" / name, {"from": "drill", "rules": {}, "needs_review": []})
                write_json(stage_dir / "audit.json", audit_doc())
                errs = mod.audit_doc_errors(audit_doc(), "1", SHA, stage_dir)
                self.assertNotIn("no audit from the drill", errs)
                write_json(stage_dir / "audit" / "linux" / name, {"rules": {}, "needs_review": []})
                errs = mod.audit_doc_errors(audit_doc(), "1", SHA, stage_dir)
                self.assertIn("no audit from the drill", errs)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            stage_dir = root / "target" / "gate" / "1"
            stage_dir.mkdir(parents=True)
            write_json(stage_dir / "audit" / "linux" / "three_doors_same_flow-g1-1.json",
                       {"rules": {}, "needs_review": []})
            errs = mod.audit_doc_errors(audit_doc(), "1", SHA, stage_dir)
            self.assertIn("no audit from the drill", errs)

    def test_gate_record_drill_marks_new_saved_audits(self):
        cases = [("2B", "tests/consumer/tests/files_2b.rs", "flow_from_a_file_runs"),
                 ("3", "tests/consumer/tests/outside_3.rs", "acp_agent_from_one_file"),
                 ("4", "tests/consumer/tests/channel_4.rs", "own_channel_receives_and_answers")]
        for batch, rel, test_name in cases:
            with self.subTest(batch=batch), tempfile.TemporaryDirectory() as tmp:
                tmp = pathlib.Path(tmp)
                (tmp / "tests" / "consumer" / "tests").mkdir(parents=True)
                (tmp / "tests" / "consumer" / "Cargo.toml").write_text("[workspace]\n", encoding="utf-8")
                (tmp / rel).write_text("// drill\n", encoding="utf-8")
                audit_dir = tmp / "target" / "audit" / batch / "linux"
                audit_dir.mkdir(parents=True)
                write_json(audit_dir / "old.json", {"rules": {}, "needs_review": []})
                fake = tmp / "bin"
                fake.mkdir()
                cargo = fake / "cargo"
                cargo.write_text(
                    "#!/usr/bin/env python3\n"
                    "import json, os, pathlib\n"
                    "d = pathlib.Path(os.environ['OA_AUDIT_DIR'])\n"
                    "p = d / %r\n"
                    "p.write_text(json.dumps({'rules': {}, 'needs_review': []}) + '\\n')\n" % f"{test_name}-g1-1.json",
                    encoding="utf-8")
                cargo.chmod(0o755)
                env = dict(os.environ, BATCH=batch, GITHUB_SHA=SHA, GITHUB_RUN_ID="9001",
                           OA_AUDIT_DIR=str(audit_dir), PATH=str(fake) + os.pathsep + os.environ.get("PATH", ""))
                proc = subprocess.run([sys.executable, "-I", str(TOOLS / "gate.py"), "record", "--step", "2",
                                       "--dir", str(tmp / "target" / "gate" / batch), "--name", "step2", "--drill"],
                                      cwd=tmp, env=env, capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                meta = json.loads((tmp / "target" / "gate" / batch / "step2.meta.json").read_text(encoding="utf-8"))
                self.assertEqual(meta["exit_code"], 0, meta)
                saved = json.loads((audit_dir / f"{test_name}-g1-1.json").read_text(encoding="utf-8"))
                self.assertEqual(saved.get("from"), "drill")
                self.assertNotIn("from", json.loads((audit_dir / "old.json").read_text(encoding="utf-8")))

    def test_sum_systems_carries_drill_marker_only_from_field(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "evals").mkdir()
            (root / "evals" / "audit.py").write_text(
                "import argparse, json, pathlib, sys\n"
                "p = argparse.ArgumentParser()\np.add_argument('--sum')\n"
                "p.add_argument('--json', action='store_true')\n"
                "a = p.parse_args(); d = pathlib.Path(a.sum)\n"
                "if not d.is_dir() or not any(d.iterdir()): sys.exit(1)\n"
                "doc = {str(i): {'bad': 0, 'of': 1, 'who': []} for i in range(1, 13)}\n"
                "doc['needs_review'] = []\nprint(json.dumps(doc))\n", encoding="utf-8")
            base = root / "target" / "audit" / "1"
            for system in ("linux", "macos", "windows"):
                (base / system).mkdir(parents=True)
                write_json(base / system / "a.json", {"rules": {}, "needs_review": []})
            write_json(base / "linux" / "three_doors_same_flow-g1-1.json",
                       {"from": "drill", "rules": {}, "needs_review": []})
            doc, errors = mod.sum_systems(root, "1", SHA, base)
            self.assertEqual(errors, [], errors)
            self.assertEqual(doc["linux"].get("from"), "drill")
            errs = mod.audit_doc_errors(doc, "1", SHA, root / "target" / "gate" / "1")
            self.assertNotIn("no audit from the drill", errs)
            write_json(base / "linux" / "three_doors_same_flow-g1-1.json", {"rules": {}, "needs_review": []})
            doc, errors = mod.sum_systems(root, "1", SHA, base)
            self.assertEqual(errors, [], errors)
            self.assertNotIn("from", doc["linux"])
            errs = mod.audit_doc_errors(doc, "1", SHA, root / "target" / "gate" / "1")
            self.assertIn("no audit from the drill", errs)

    def test_skip_night_needs_all_three_jobs_present_and_skipped(self):
        mod = load_audit_tool()
        green = {"run": 9000, "commit": SHA, "skip": False, "jobs": green_jobs(), "needs_review": []}
        good = {"run": 9001, "commit": SHA, "skip": True, "jobs": skip_jobs(), "needs_review": []}
        errors, _ = mod.nightly_errors(nightly_doc([green, good]), {}, "1", SHA)
        self.assertEqual(errors, [], errors)
        for jobs, missing in (({"scenarios": "skipped"}, ["crash", "faults"]),
                              ({"scenarios": "skipped", "crash": "skipped"}, ["faults"]),
                              ({"scenarios": "skipped", "crash": "skipped", "faults": "success"}, ["faults"])):
            with self.subTest(jobs=jobs):
                run = {"run": 9001, "commit": SHA, "skip": True, "jobs": jobs, "needs_review": []}
                errors, _ = mod.nightly_errors(nightly_doc([green, run]), {}, "1", SHA)
                joined = "\n".join(errors)
                for job in missing:
                    self.assertIn(job, joined)
                self.assertIn("9001", joined)

    def test_duplicate_job_rows_are_red(self):
        mod = load_audit_tool()
        run = {"run": 9001, "commit": SHA, "skip": False,
               "jobs": [{"name": "scenarios", "conclusion": "failure"},
                        {"name": "scenarios", "conclusion": "success"},
                        {"name": "crash", "conclusion": "success"},
                        {"name": "faults", "conclusion": "success"}],
               "needs_review": []}
        errors, _ = mod.nightly_errors(nightly_doc([run]), {}, "1", SHA)
        joined = "\n".join(errors)
        self.assertIn("9001", joined)
        self.assertIn("scenarios", joined)
        self.assertIn("duplicate", joined)

    def test_job_names_match_exactly_not_by_substring(self):
        mod = load_audit_tool()
        self.assertNotEqual(mod._job_key("failure-in-faults"), "faults")
        self.assertNotEqual(mod._job_key("default"), "faults")
        self.assertNotEqual(mod._job_key("walkthrough"), "walk")
        self.assertEqual(mod._job_key("faults"), "faults")
        for jobs, missing in (({"default": "success", "crash": "success", "faults": "success"}, "scenarios"),
                              ({"scenarios": "success", "crash": "success", "failure-in-faults": "success"}, "faults")):
            with self.subTest(jobs=jobs):
                run = {"run": 9001, "commit": SHA, "skip": False, "jobs": jobs, "needs_review": []}
                errors, _ = mod.nightly_errors(nightly_doc([run]), {}, "1", SHA)
                self.assertTrue(any("9001" in e and missing in e for e in errors), errors)

    def test_review_request_missing_method_or_address_is_red(self):
        mod = load_audit_tool()
        base = {"id": "s1#1", "system": "linux"}
        missing = mod._review_item_errors(base, "x", True)
        empty = mod._review_item_errors(dict(base, request={}), "x", True)
        self.assertEqual(missing, empty)
        self.assertTrue(missing)
        for req, needles in (({}, ["method", "what", "time"]),
                             ({"what": "/orders", "at_ms": 1}, ["method"]),
                             ({"method": "POST", "at_ms": 1}, ["what", "path", "url"])):
            with self.subTest(req=req):
                errs = mod._review_item_errors(dict(base, request=req), "x", True)
                joined = "\n".join(errs)
                self.assertTrue(errs, errs)
                for needle in needles:
                    self.assertIn(needle, joined)
        item = dict(base, request={"method": "POST", "path": "/orders", "at": 1})
        self.assertEqual(mod._review_item_errors(item, "x", True), [])

    def test_gate_step4_strict_checks_result_and_faults(self):
        import runpy
        for inject, want in (("good", ""), ("failed", "faults: fail"), ("missing", "faults: no result")):
            with self.subTest(inject=inject), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp) / "repo"
                (root / "tools").mkdir(parents=True)
                for _p in TOOLS.glob("gate*.py"):
                    (root / "tools" / _p.name).write_text(_p.read_text(encoding="utf-8"), encoding="utf-8")
                stage_dir = root / "target" / "gate" / "1"
                stage_dir.mkdir(parents=True)
                audit = audit_doc()
                write_json(stage_dir / "candidate.json", {"commit": SHA})
                write_json(stage_dir / "audit.json", audit)
                write_json(stage_dir / "audit" / "linux" / "drill-1.json", {"from": "drill", "rules": {}, "needs_review": []})
                (stage_dir / "step4-audit.raw.log").write_text(json.dumps(audit), encoding="utf-8")
                write_json(stage_dir / "step4-audit.meta.json", {"commit": SHA, "start": "2026-12-28T00:00:00Z",
                    "end": "2026-12-28T00:01:00Z", "exit_code": 0, "raw": "step4-audit.raw.log"})
                write_json(stage_dir / "nightly.json", {"commit": SHA, "from": OTHER, "last_green": SHA, "runs": [
                    {"run": 9001, "commit": SHA, "skip": False, "jobs": green_jobs(), "needs_review": []}]})
                if inject != "missing":
                    raw = "failed\n" if inject == "failed" else "passed\n"
                    (stage_dir / "step4-inject.raw.log").write_text(raw, encoding="utf-8")
                    write_json(stage_dir / "step4-inject.meta.json", {"commit": SHA, "start": "2026-12-28T00:00:00Z",
                        "end": "2026-12-28T00:01:00Z", "exit_code": 1 if inject == "failed" else 0,
                        "raw": "step4-inject.raw.log"})
                with unittest.mock.patch.dict(sys.modules), unittest.mock.patch.object(sys, "path", list(sys.path)):
                    [sys.modules.pop(_m, None) for _m in list(sys.modules) if _m.startswith("gate_")]
                    mod = runpy.run_path(str(root / "tools" / "gate.py"))
                    errors = mod["_stage_result_errors"](root, "1")[0]
                step4 = [e for e in errors if e.startswith("step 4:")]
                if want:
                    self.assertTrue(any(want in e for e in step4), step4)
                else:
                    self.assertFalse(any("faults:" in e or "audit: " in e for e in step4), step4)

    def test_job_names_strip_system_suffix_and_aggregate_all_rows(self):
        mod = load_audit_tool()
        self.assertEqual(mod._job_key("scenarios (ubuntu-24.04)"), "scenarios")
        self.assertEqual(mod._job_key("explore (macos-15)"), "explore")
        self.assertNotEqual(mod._job_key("failure-in-faults"), "faults")
        self.assertNotEqual(mod._job_key("walkthrough"), "walk")
        for jobs, want in (
            ([{"name": "scenarios (ubuntu-24.04)", "conclusion": "failure"},
              {"name": "scenarios (macos-15)", "conclusion": "success"}], "failure"),
            ([{"name": "scenarios (ubuntu-24.04)", "conclusion": "success"},
              {"name": "scenarios (macos-15)", "conclusion": "failure"}], "failure"),
            ([{"name": "scenarios (ubuntu-24.04)", "conclusion": "success"},
              {"name": "scenarios (macos-15)", "conclusion": "success"}], "success"),
        ):
            with self.subTest(jobs=jobs):
                orig = mod._gh_json
                mod._gh_json = lambda *a, **k: ({"total_count": len(jobs), "jobs": jobs}, "")
                try:
                    got, err = mod._run_jobs(pathlib.Path("."), "o/r", 9001)
                finally:
                    mod._gh_json = orig
                self.assertEqual(err, "", err)
                self.assertEqual(got["scenarios"], want)
                run = {"run": 9001, "commit": SHA, "skip": False, "jobs": jobs, "needs_review": []}
                self.assertEqual(mod._run_jobs_by_key(run)["scenarios"], want)
        skip = {"run": 9002, "commit": SHA, "skip": True, "jobs": [
            {"name": "scenarios (ubuntu-24.04)", "conclusion": "failure"},
            {"name": "scenarios (macos-15)", "conclusion": "skipped"},
            {"name": "crash", "conclusion": "skipped"}, {"name": "faults", "conclusion": "skipped"}],
            "needs_review": []}
        errors, _ = mod.nightly_errors(nightly_doc([skip]), {}, "1", SHA)
        self.assertTrue(any("9002" in e and "scenarios" in e for e in errors), errors)

    def test_fetch_runs_selects_range_before_local_commit_check(self):
        mod = load_audit_tool()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            root.mkdir()

            def git(*a):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", *a],
                                      cwd=root, check=True, capture_output=True, text=True).stdout.strip()

            git("init", "-b", "main")
            git("commit", "--allow-empty", "-m", "base")
            base = git("rev-parse", "HEAD")
            git("commit", "--allow-empty", "-m", "candidate")
            cand = git("rev-parse", "HEAD")
            missing = "d" * 40
            rows = {"workflow_runs": [
                {"id": 9001, "head_sha": missing, "created_at": "2026-12-27T02:00:00Z", "conclusion": "success"},
                {"id": 9002, "head_sha": cand, "created_at": "2026-12-28T02:00:00Z", "conclusion": "success"}]}
            orig = mod._gh_json
            mod._gh_json = lambda *a, **k: (rows, "")
            try:
                got, err = mod._fetch_runs(root, "o/r", {base, cand})
            finally:
                mod._gh_json = orig
            self.assertEqual(err, "", err)
            self.assertEqual([r["id"] for r in got], [9002])
            bad = copy.deepcopy(rows)
            bad["workflow_runs"][0]["created_at"] = "yesterday"
            mod._gh_json = lambda *a, **k: (bad, "")
            try:
                got, err = mod._fetch_runs(root, "o/r", {base, cand})
            finally:
                mod._gh_json = orig
            self.assertIsNone(got)
            self.assertIn("bad created_at", err or "")



    def test_validate_jobs_keeps_document_errors_with_rows(self):
        import runpy
        g = runpy.run_path(str(TOOLS / "gate.py"))
        good_row = {"id": "J16", "status": "pass", "authorized": True, "disclosed": False,
                    "commit": SHA, "package": "pkg", "criteria": "crit", "step": "9"}
        base = {"commit": SHA, "package": "pkg", "criteria": "crit", "result": "pass",
                "jobs": [good_row]}
        cases = (
            ("result is for another commit", dict(base, commit=OTHER), "result is for another commit"),
            ("result fail", dict(base, result="fail", message="bad"), "bad"),
            ("missing package", dict(base, package=""), "missing package"),
            ("missing criteria", dict(base, criteria=""), "missing criteria"),
        )
        for label, doc, needle in cases:
            with self.subTest(label=label):
                errors = g["_validate_jobs"](doc, "1", SHA)[0]
                self.assertTrue(any(needle in e for e in errors), errors)

    def test_old_gate_top_level_names_are_all_visible(self):
        import runpy
        g = runpy.run_path(str(TOOLS / "gate.py"))
        old_names = OLD_TOP_LEVEL_NAMES
        missing = [name for name in old_names if name not in g]
        self.assertEqual(missing, [])


OLD_TOP_LEVEL_NAMES = ['BIG', 'B_ONLY_SCENES', 'DRILL_FILES', 'EXCLUDED_FILES', 'EXCLUDED_PREFIXES', 'GATE_SELFTEST_CLASSES',
'GATE_STAGE_BY_VERSION', 'JOBS_PARITY', 'JUDGE_V1_SAMPLE', 'J_DUE_COUNTS', 'PACKAGES', 'PROGRESSIVE_ROWS',
'REAL_EVIDENCE_FILES', 'RESULT_LABELS', 'SKIP_PARITY', 'SMALL', 'STAGES_ORDER', 'STAGE_FILES', 'STAGE_RANK',
'UX_BY_STAGE', '_AUDIT_MOD', '_BOOTSTRAP_CACHE', '_REPO_OVERRIDE', '_acceptance_errors', '_accepted_status',
'_artifact_id', '_audit_mod', '_bootstrap_module', '_branch_contains', '_ca_manifest', '_ca_marker_states',
'_commit_of', '_disclosed_suites', '_display_name', '_due', '_due_scenes', '_ensure_commit', '_entries_state',
'_ev_pending_gate', '_ev_step1', '_ev_step2', '_ev_step3', '_ev_step4', '_ev_step5', '_ev_step6', '_ev_step7',
'_ev_step9', '_eval_runner', '_expand_tokens', '_expected_gate_app', '_field_valid', '_fn_matches',
'_gate_candidate', '_gh', '_gh_api', '_gh_api_result', '_gh_bytes', '_git', '_git_text',
'_github_expressions', '_has_commit', '_has_secret_usage', '_if_value', '_is_pass', '_issue_lookup',
'_items_of', '_job_blocks', '_job_matrix_oses', '_job_parts', '_jobs_due', '_judge_due',
'_last_nightly_segment', '_live_guard', '_load_artifacts_mapping', '_load_result', '_main_guarded',
'_meta_common', '_meta_json_text', '_meta_load', '_meta_raw_text', '_model_recorded', '_mutant_critical',
'_mutant_verdict_errors', '_nightly_jobs', '_no_mutants_messages', '_normalize_model', '_not_run_disclosure',
'_parity_inspect', '_parse_duration_seconds', '_parse_finish_runs', '_parse_review', '_parse_slowdown',
'_parse_tag', '_parse_test_log', '_parse_test_log_entries', '_parse_yaml_list', '_print_errors',
'_prog_matches', '_progressive_due', '_progressive_raw_states', '_raw_row_passed', '_raw_stage_evidence',
'_raw_text_status', '_read_acceptance', '_real_clock_ok', '_record_note_value', '_repo_name',
'_review_file_errors', '_run_contains', '_run_recorded', '_scene_due_cases', '_secret_names',
'_section_value', '_sections_ok', '_session_record_for', '_stage_index', '_stage_result_errors',
'_stage_review_cards', '_step_for_name', '_steps', '_strip_yaml_comments', '_task_cards', '_toml', '_utc_now',
'_validate_jobs', '_validate_judge', '_verdicts_doc', '_verdicts_entries', '_verdicts_map', 'argparse',
'artifact_id_command', 'assign_slots', 'cheap_steps_errors', 'check_jobs_run', 'ci_jobs', 'collections',
'compare_exports', 'compare_hosted', 'datetime', 'digest_lines', 'due_python_command', 'feature_tree',
'fin_run_pass', 'gate_passed_errors', 'gate_stage_for_tag', 'importlib', 'io', 'job_manifest', 'json', 'main',
'main_proof_errors', 'nextest_fail_fast_errors', 'normalize_ci', 'os', 'outer_eval_lines', 'packaged_paths',
'pathlib', 'progressive_manifest', 'provenance_errors', 're', 'record_command', 'release_errors',
'report_step_errors', 'requeue_after_removal', 'route_table', 'run_nextest', 'secrets_reachable',
'selftest_command', 'session_record_command', 'set_repo_override', 'stage_report', 'subprocess', 'sys',
'testkit_errors', 'threading', 'tree_digest', 'unchanged_errors', 'watch_offline', 'zipfile']


if __name__ == "__main__":
    unittest.main()
