import argparse
import collections
import datetime
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import re
import runpy
import subprocess
import sys
import tempfile
import threading
import tomllib
import zipfile
def _stage_result_errors(root, stage):
    root = pathlib.Path(root)
    stage_dir = root / "target" / "gate" / stage
    docs_dir = root / "docs" / "gates"
    errors = []
    errors_by_step = collections.defaultdict(list)
    not_due_lines = []
    def add(step, msg):
        if msg and msg not in errors_by_step[step]:
            errors_by_step[step].append(msg)
    repo = _repo_name(root)
    if not repo:
        add(0, "github repository is not configured (GH_REPO/GITHUB_REPOSITORY)")
    candidate = ""
    cand_doc, _ = _load_result(stage_dir / "candidate.json")
    if cand_doc:
        candidate = _commit_of(cand_doc)
    loaded = {}
    for sysname in ("linux", "macos", "windows"):
        path = stage_dir / f"{sysname}.json"
        doc, text = _load_result(path)
        loaded[path.name] = (doc, text)
        if not candidate and doc:
            candidate = _commit_of(doc)
    if not candidate:
        for path in sorted(stage_dir.glob("*.meta.json")):
            doc = _meta_load(path) if "_meta_load" in globals() else None
            if doc and _commit_of(doc):
                candidate = _commit_of(doc)
                break
    if not candidate:
        for path in sorted(stage_dir.glob("*")):
            if path.is_file() and path.suffix in (".json", ".txt"):
                doc, _ = _load_result(path)
                if doc and _commit_of(doc):
                    candidate = _commit_of(doc)
                    break
    due_scenes = _due_scenes(root, stage)
    raw_docs, raw_errors, raw_not_due, raw_test_status = _raw_stage_evidence(root, stage_dir, stage, candidate)
    for raw_step, raw_msg in raw_errors:
        add(raw_step, raw_msg)
    for item in raw_not_due:
        not_due_lines.append(item)
    for sysname in ("linux", "macos", "windows"):
        path = stage_dir / f"{sysname}.json"
        if path.name in raw_docs:
            doc, text = raw_docs[path.name]
            loaded[path.name] = (doc, text)
            if path.is_file():
                sdoc, _ = _load_result(path)
                if isinstance(sdoc, dict) and "result" in sdoc:
                    if _is_pass(sdoc.get("result")) and not _is_pass(doc.get("result")):
                        add(1, f"{sysname}: summary JSON says pass but raw output failed")
                    if _is_pass(sdoc.get("result")) != _is_pass(doc.get("result")):
                        add(1, f"{sysname}.json: summary disagrees with raw log")
        else:
            doc, text = loaded.get(path.name, _load_result(path))
        if (not path.is_file() and path.name not in raw_docs) or not str(text).strip() or doc is None:
            add(1, f"{sysname}: no result")
            continue
        commit = _commit_of(doc)
        if not commit or (candidate and commit != candidate):
            add(1, f"{sysname}: result is for another commit")
        if "result" not in doc or not _is_pass(doc.get("result")):
            add(1, f"{sysname}: {doc.get('message') or doc.get('result') or 'result: no result'}")
        scenes = doc.get("scenes")
        if scenes is None and isinstance(doc.get("results"), (list, dict)):
            scenes = doc.get("results")
        if isinstance(scenes, dict):
            scene_items = list(scenes.items())
        elif isinstance(scenes, list):
            scene_items = []
            for item in scenes:
                if isinstance(item, dict):
                    scene_items.append((str(item.get("name") or item.get("id") or ""), item.get("status", item.get("result"))))
        else:
            scene_items = []
        if len(scene_items) == 0:
            add(1, f"{sysname}: 0 scenes")
            continue
        scene_map = {}
        for name, status in scene_items:
            st = str(status if not isinstance(status, dict) else status.get("status", status.get("result"))).strip().lower()
            scene_map[str(name)] = st
            not_run = (isinstance(status, dict) and st in ("not run", "not_run") and status.get("authorized") is False and status.get("disclosed") is True)
            if not_run:
                line = f"{name}: not run on {sysname} (authorized false, disclosed)"
                if line not in not_due_lines:
                    not_due_lines.append(line)
                continue
            if st == "skipped":
                add(1, f"{name}: skipped on {sysname}")
            elif st not in ("pass", "passed", "ok", "success", "green"):
                add(1, f"{name}: {st or 'no result'} on {sysname}")
        if due_scenes is not None:
            scene_ids = due_scenes.get(sysname, []) if isinstance(due_scenes, dict) else due_scenes
            for scene_id in scene_ids:
                if scene_id not in scene_map:
                    add(1, f"{scene_id}: no result on {sysname}")
    if not candidate:
        add(1, "candidate: no result")
    def check_common(step, filename, label):
        path = stage_dir / filename
        if filename in raw_docs:
            doc, text = raw_docs[filename]
            if not text:
                text = json.dumps(doc, ensure_ascii=False)
            if path.is_file():
                sdoc, _ = _load_result(path)
                if isinstance(sdoc, dict) and "result" in sdoc:
                    if _is_pass(sdoc.get("result")) and not _is_pass(doc.get("result")):
                        add(step, f"{label}: summary JSON says pass but raw output failed")
                    if _is_pass(sdoc.get("result")) != _is_pass(doc.get("result")):
                        add(step, f"{filename}: summary disagrees with raw log")
        else:
            doc, text = _load_result(path)
        loaded[filename] = (doc, text)
        text = str(text or "")
        if (not path.is_file() and filename not in raw_docs) or not text.strip() or doc is None:
            add(step, f"{label}: no result")
            return None
        commit = _commit_of(doc)
        if not commit or (candidate and commit != candidate):
            add(step, f"{label}: result is for another commit")
        items = _items_of(doc)
        if items is not None and len(items) == 0:
            add(step, f"{label}: 0 items")
            return doc
        if doc.get("count") == 0:
            add(step, f"{label}: 0 items")
            return doc
        return doc
    for step in range(2, 8):
        names = list(STAGE_FILES[step])
        docs = []
        for name in names:
            doc = check_common(step, name, RESULT_LABELS.get(name, pathlib.Path(name).stem))
            docs.append(doc)
        if step == 2:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(2, str(doc.get("message") or doc.get("result") or "result: no result"))
                if "crates_changed" not in doc:
                    add(2, "drill: missing crates_changed")
                else:
                    try:
                        if int(doc.get("crates_changed")) != 0:
                            add(2, "drill: crates changed")
                    except (TypeError, ValueError):
                        add(2, "drill: crates_changed is not a number")
        elif step == 3:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(3, str(doc.get("message") or doc.get("result") or "result: no result"))
                gates = doc.get("gates")
                if not isinstance(gates, dict):
                    add(3, "usability: missing gates")
                else:
                    for gate_name, first in (("usability", "1"), ("asks", "2A")):
                        if gate_name not in gates:
                            add(3, f"{gate_name}: no result")
                            continue
                        value = gates.get(gate_name)
                        token = str(value).strip().lower()
                        if token in ("not due", "not_due", "没到期"):
                            if _due(stage, first):
                                add(3, f"{gate_name}: not due but batch {stage} is due")
                            else:
                                not_due_lines.append(f"{gate_name}: not due")
                        elif not _is_pass(value):
                            add(3, f"{gate_name}: {value}")
            if _due(stage, "2A"):
                daily_path = stage_dir / "daily.json"
                if "daily.json" in raw_docs and not daily_path.is_file():
                    daily_doc, daily_text = raw_docs["daily.json"]
                    if not daily_text:
                        daily_text = json.dumps(daily_doc, ensure_ascii=False)
                    loaded["daily.json"] = (daily_doc, daily_text)
                else:
                    daily_doc, daily_text = _load_result(daily_path)
                if (not daily_path.is_file() and "daily.json" not in raw_docs) or not str(daily_text).strip() or daily_doc is None:
                    add(3, "daily: no result")
                else:
                    dcommit = _commit_of(daily_doc)
                    if not dcommit or (candidate and dcommit != candidate):
                        add(3, "daily: result is for another commit")
                    dgates = daily_doc.get("gates")
                    if isinstance(dgates, dict):
                        for gate_name in ("usability", "asks"):
                            if gate_name not in dgates:
                                add(3, f"daily {gate_name}: no result")
                            elif not _is_pass(dgates.get(gate_name)):
                                add(3, f"daily {gate_name}: {dgates.get(gate_name)}")
                    elif isinstance(daily_doc.get("asks"), dict):
                        if not _is_pass(daily_doc.get("asks")):
                            add(3, f"daily asks: {daily_doc.get('asks')}")
                    else:
                        add(3, "daily: no asks result")
        elif step == 4:
            ga = _audit_mod()
            strict = bool(ga and ga.strict_mode(root, stage_dir, docs[0] if docs else None))
            for doc, name in zip(docs, names):
                if doc is None:
                    continue
                if strict:
                    for msg in ga.step4_errors(root, stage_dir, stage, candidate, doc)[0]:
                        add(4, msg)
                    continue
                label = RESULT_LABELS.get(name, pathlib.Path(name).stem)
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(4, str(doc.get("message") or doc.get("result") or f"{label}: result: no result"))
                counts = doc.get("counts")
                if not isinstance(counts, dict) or not counts:
                    add(4, f"{label}: missing counts")
                else:
                    for key, value in counts.items():
                        if value != 0:
                            add(4, f"{key}: {value}")
                if isinstance(doc.get("errors"), list) and len(doc.get("errors")) > 0:
                    add(4, f"audit errors: {len(doc['errors'])}")
                elif isinstance(doc.get("errors"), int) and doc.get("errors") != 0:
                    add(4, f"audit errors: {doc.get('errors')}")
                if "faults" not in doc or not _is_pass(doc.get("faults")):
                    add(4, f"faults: {doc.get('faults') if 'faults' in doc else 'no result'}")
        elif step == 5:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(5, str(doc.get("message") or doc.get("result") or "result: no result"))
                if "files" not in doc:
                    add(5, "coverage: missing files")
                else:
                    try:
                        if int(doc.get("files")) <= 0:
                            add(5, "coverage: 0 files")
                    except (TypeError, ValueError):
                        add(5, "coverage: files is not a number")
        elif step == 6:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(6, str(doc.get("message") or doc.get("result") or "result: no result"))
                if "survivors" not in doc or not isinstance(doc.get("survivors"), list):
                    add(6, "mutants: missing survivors list")
                else:
                    for e in _mutant_verdict_errors(root, stage, doc.get("survivors")):
                        add(6, e)
        elif step == 7:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc:
                    add(7, "perf: missing result")
                elif not _is_pass(doc.get("result")):
                    add(7, str(doc.get("message") or doc.get("result")))
                if "slowdown_percent" not in doc and not doc.get("baseline_missing"):
                    add(7, "perf: missing slowdown_percent")
                if doc.get("baseline_missing") and not str(doc.get("baseline") or "").strip():
                    add(7, "perf: baseline missing without explanation")
                if doc.get("baseline_missing") and stage != "1":
                    add(7, f"perf: baseline missing for batch {stage}")
                slowdown = _parse_slowdown(doc.get("slowdown_percent", doc.get("slowdown")))
                if doc.get("slowdown_percent") is not None or doc.get("slowdown") is not None:
                    if slowdown is None:
                        add(7, "perf: slowdown_percent is not a number")
                if slowdown is None:
                    slowdown = 0.0
                reason = str(doc.get("reason") or "").strip()
                hard_bad = False
                if isinstance(doc.get("hard_limits"), dict):
                    hard_bad = any(not _is_pass(v) for v in doc["hard_limits"].values())
                for hk in ("hard_limit", "hard_line", "over_limit"):
                    if doc.get(hk) is not None and not _is_pass(doc.get(hk)):
                        hard_bad = True
                joined = (str(doc.get("result") or "") + " " + str(doc.get("message") or "")).lower()
                if any(word in joined for word in ("hard line", "hard limit", "硬线", "超限")):
                    if not _is_pass(doc.get("result")):
                        hard_bad = True
                if hard_bad:
                    add(7, str(doc.get("message") or "performance hard limit failed"))
                if slowdown >= 20 and not reason:
                    text = doc.get("message") or (str(doc.get("result")) if not _is_pass(doc.get("result")) else "")
                    if not text:
                        text = f"performance: {slowdown:g}% slower without reason"
                    add(7, str(text))
                due_ux = UX_BY_STAGE.get(stage, [])
                ux = doc.get("ux") if isinstance(doc.get("ux"), dict) else {}
                for key in due_ux:
                    if key not in ux:
                        add(7, f"{key}: no result")
                    elif not _is_pass(ux.get(key)):
                        add(7, f"{key}: {ux.get(key)}")
                observations = doc.get("observations")
                if due_ux:
                    if not isinstance(observations, dict):
                        add(7, "observations: no comparison")
                    else:
                        for key in due_ux:
                            if not str(observations.get(key) or "").strip():
                                add(7, f"observations: no comparison for {key}")
    if stage not in ("A", "B"):
        finish_name = f"finish-{stage}.json"
        finish_doc = check_common(9, finish_name, f"finish-{stage}")
        if finish_doc is not None:
            if finish_doc.get("result") is not None and not _is_pass(finish_doc.get("result")):
                add(9, str(finish_doc.get("message") or finish_doc.get("result")))
            runs = finish_doc.get("runs")
            if isinstance(runs, list):
                if len(runs) == 0:
                    add(9, f"finish-{stage}: 0 runs")
                elif len(runs) != 3 or not all(_is_pass(x) for x in runs):
                    add(9, f"finish-{stage}: runs did not all pass")
            else:
                add(9, f"finish-{stage}: no runs")
    judge_doc = check_common(9, "judge-all.json", "judge-all")
    if judge_doc is not None:
        for e in _validate_judge(judge_doc, stage, candidate, "judge-all", root):
            add(9, e)
    jobs_doc = None
    jobs_path = stage_dir / "jobs.json"
    jobs_summary = None
    raw_jobs = "jobs.json" in raw_docs
    if raw_jobs:
        jobs_doc, _ = raw_docs["jobs.json"]
        loaded["jobs.json"] = (jobs_doc, "")
        if jobs_path.is_file():
            jobs_summary, _ = _load_result(jobs_path)
    elif jobs_path.is_file():
        jobs_doc, _ = _load_result(jobs_path)
        loaded["jobs.json"] = (jobs_doc, "")
        if jobs_doc is None:
            add(9, "jobs: no result")
    elif isinstance(judge_doc, dict) and isinstance(judge_doc.get("jobs"), list):
        jobs_doc = {"commit": candidate, "package": judge_doc.get("package") or "pkg", "criteria": judge_doc.get("criteria") or "criteria", "jobs": judge_doc.get("jobs")}
    if jobs_doc is not None:
        jerrs, due_lines, pending_lines, pkg, crit = _validate_jobs(jobs_doc, stage, candidate, root)
        for e in jerrs:
            add(9, e)
        if raw_jobs and isinstance(jobs_summary, dict) and jerrs:
            srows = jobs_summary.get("jobs") if isinstance(jobs_summary.get("jobs"), list) else []
            spass = (_is_pass(jobs_summary.get("result")) if "result" in jobs_summary
                     else bool(srows) and all(isinstance(x, dict) and _is_pass(x.get("status")) for x in srows))
            if spass:
                add(9, "jobs: summary JSON says pass but raw output failed")
                add(9, "jobs.json: summary disagrees with raw log")
            elif isinstance(jobs_summary, dict) and "result" in jobs_summary and not _is_pass(jobs_summary.get("result")) and not jerrs:
                add(9, "jobs.json: summary disagrees with raw log")
        if isinstance(judge_doc, dict):
            jpkg = str(judge_doc.get("package") or "")
            jcrit = str(judge_doc.get("criteria") or "")
            if jpkg and pkg and jpkg != pkg:
                add(9, "jobs: package differs from judge-all")
            if jcrit and crit and jcrit != crit:
                add(9, "jobs: criteria differs from judge-all")
    else:
        due_lines, pending_lines, pkg, crit = [], [], "", ""
        if stage != "0":
            add(9, "jobs: no result")
    artifacts_map = stage_dir / "artifacts.json"
    artifacts_mapping = None
    if artifacts_map.is_file():
        mapping, duplicates = _load_artifacts_mapping(artifacts_map)
        if mapping is None:
            add(0, "artifacts.json: invalid JSON or not an object")
        else:
            artifacts_mapping = mapping
            for key in duplicates:
                rel = str(key).replace("\\", "/")
                add(_step_for_name(rel), f"{rel}: duplicate artifact entry")
    if isinstance(artifacts_mapping, dict):
        for key in artifacts_mapping:
            rel = str(key).replace("\\", "/")
            if not rel or rel.startswith("/") or ".." in rel.split("/"):
                add(0, f"artifacts.json: bad path {rel}")
                continue
            if not (stage_dir / rel).is_file():
                add(_step_for_name(rel), f"{rel}: listed but missing")
    artifact_meta_cache = {}
    zip_cache = {}
    run_cache = {}
    expected_artifact_name = f"gate-{stage}"
    def artifact_zip(art_id):
        if art_id in zip_cache:
            return zip_cache[art_id]
        data, err = _gh_bytes(root, ["api", f"repos/{repo}/actions/artifacts/{art_id}/zip"])
        if data is None:
            zip_cache[art_id] = (None, err)
        else:
            zip_cache[art_id] = (data, "")
        return zip_cache[art_id]
    def artifact_meta(art_id):
        if art_id in artifact_meta_cache:
            return artifact_meta_cache[art_id]
        art, err = _gh_api_result(root, f"actions/artifacts/{art_id}")
        artifact_meta_cache[art_id] = (art, err)
        return art, err
    evidence = []
    if stage_dir.is_dir():
        for path in sorted(stage_dir.rglob("*")):
            if path.is_file() and path.name != "artifacts.json":
                rel = str(path.relative_to(stage_dir)).replace("\\", "/")
                evidence.append((rel, path))
    real_verified = set()
    for rel, path in evidence:
        name = path.name
        doc = loaded.get(name, (None, ""))[0] if isinstance(loaded.get(name), tuple) else None
        if name.endswith((".raw.log", ".stdout.log")):
            doc = None
        elif doc is None:
            doc, _ = _load_result(path)
        aid = _artifact_id(root, stage_dir, rel, doc)
        step = _step_for_name(rel)
        if aid is None:
            add(step, f"{rel}: no artifact id")
            continue
        if not repo:
            add(step, f"artifact {aid}: repository is not configured")
            continue
        art, err = artifact_meta(aid)
        if err or not isinstance(art, dict) or not art:
            add(step, f"artifact {aid}: query failed" + (f": {err}" if err else ""))
            continue
        file_ok = True
        art_name = str(art.get("name") or "")
        if not art_name:
            add(step, f"artifact {aid}: missing name")
            file_ok = False
        elif art_name != expected_artifact_name:
            add(step, f"artifact {aid}: wrong artifact {art_name}")
            file_ok = False
        wr = art.get("workflow_run") if isinstance(art.get("workflow_run"), dict) else {}
        run_id = str(wr.get("id") or art.get("run_id") or "")
        if not run_id:
            add(step, f"artifact {aid}: missing run id")
            file_ok = False
        else:
            rdoc, rerr = run_cache.get(run_id, (None, "not loaded"))
            if run_id not in run_cache:
                rdoc, rerr = _gh_api_result(root, f"actions/runs/{run_id}")
                run_cache[run_id] = (rdoc, rerr)
            if rerr or not isinstance(rdoc, dict) or not rdoc:
                add(step, f"artifact {aid}: query run failed" + (f": {rerr}" if rerr else ""))
                file_ok = False
            elif str(rdoc.get("path") or "") != ".github/workflows/manual.yml":
                add(step, f"artifact {aid}: wrong workflow")
                file_ok = False
        run_commit = str(wr.get("head_sha") or art.get("head_sha") or art.get("commit") or "")
        if not run_commit:
            add(step, f"artifact {aid}: missing commit")
            file_ok = False
        elif candidate and run_commit != candidate:
            add(step, f"artifact {aid} ran on another commit")
            file_ok = False
        doc_run = str(doc.get("run") or "") if isinstance(doc, dict) else ""
        art_run = str(wr.get("id") or art.get("run_id") or "")
        if doc_run and art_run and doc_run != art_run:
            add(step, f"artifact {aid}: from another run")
            file_ok = False
        digest = str(art.get("digest") or "")
        if not digest:
            add(step, f"artifact {aid}: missing digest")
            continue
        hexd = digest.split(":", 1)[1] if digest.startswith("sha256:") else digest
        local = hashlib.sha256(path.read_bytes()).hexdigest()
        if local == hexd:
            if file_ok:
                real_verified.add(rel)
            continue
        zdata, zerr = artifact_zip(aid)
        ok = False
        if zdata is not None and hashlib.sha256(zdata).hexdigest() == hexd:
            try:
                with zipfile.ZipFile(io.BytesIO(zdata)) as zf:
                    members = []
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        mrel = info.filename.replace("\\", "/")
                        while mrel.startswith("./"):
                            mrel = mrel[2:]
                        if mrel in members:
                            add(_step_for_name(mrel), f"{mrel}: duplicate in artifact {aid}")
                        members.append(mrel)
                        if mrel != "artifacts.json" and not (stage_dir / mrel).is_file():
                            add(_step_for_name(mrel), f"{mrel}: missing from artifact {aid}")
                        if mrel != rel:
                            continue
                        content = zf.read(info)
                        if hashlib.sha256(content).hexdigest() == local:
                            ok = True
            except Exception:
                ok = False
        if not ok:
            add(step, f"{rel} does not match artifact {aid}")
        elif file_ok:
            real_verified.add(rel)
    if repo:
        data, nerr = _gh_api_result(root, "actions/workflows/nightly.yml/runs?per_page=100")
        if nerr: add(1, f"nightly: query failed: {nerr}")
        elif not isinstance(data, dict) or not isinstance(data.get("workflow_runs"), list) or not data.get("workflow_runs"):
            add(1, "nightly: no result")
        else:
            runs = [r for r in data["workflow_runs"] if isinstance(r, dict)]
            completed = [r for r in runs if str(r.get("status") or "completed").strip().lower() == "completed" and str(r.get("conclusion") or "").strip()]
            candidate_runs = [r for r in runs if candidate and str(r.get("head_sha") or "") == candidate]
            cand_completed = sorted([r for r in candidate_runs if r in completed], key=lambda r: str(r.get("updated_at") or r.get("created_at") or ""), reverse=True)
            if not candidate_runs or not cand_completed: add(1, f"nightly has not run on {candidate[:7] or candidate}")
            elif str(cand_completed[0].get("conclusion") or "").strip().lower() != "success":
                add(1, f"nightly is red since {str(cand_completed[0].get('head_sha') or candidate)[:7]}")
    reviews = []
    if docs_dir.is_dir():
        for path in sorted(docs_dir.glob(f"{stage}-review-*.md")):
            for e in _review_file_errors(path):
                add(10, e)
            text, rerr = _read_acceptance(path)
            rev = _parse_review(text or "", path)
            rev["path_str"] = str(path.relative_to(root))
            reviews.append(rev)
    review_errors, section_errors = _acceptance_errors(root, stage, candidate, reviews, True)
    for name in section_errors:
        add(8, f"{name}: no result")
    for msg in review_errors:
        add(10, msg)
    real_line = "real models: not run"
    real_files = [stage_dir / name for name in ("real.json", "real.jsonl", "real.txt") if (stage_dir / name).is_file()]
    real_unverified = [p.name for p in real_files if p.name not in real_verified]
    if real_files:
        commits = []
        statuses = []
        def real_commit(value):
            if not value:
                add(9, "real models: missing commit")
                return
            commits.append(value)
            if candidate and value != candidate:
                add(9, "real models: result is for another commit")
        def real_status(value):
            s = "" if value is None else str(value).strip().lower()
            if not s:
                add(9, "real models: missing result")
                return
            statuses.append(s)
        def row_status(item):
            found = False
            for key in ("result", "status"):
                if key in item:
                    found = True
                    real_status(item.get(key))
            for key in ("runs", "results"):
                val = item.get(key)
                if isinstance(val, list):
                    for sub in val:
                        found = True
                        if isinstance(sub, dict):
                            real_status(sub.get("status", sub.get("result")))
                        else:
                            real_status(sub)
            return found
        def real_row(item, require_status=True):
            if not isinstance(item, dict):
                add(9, "real models: missing commit")
                add(9, "real models: missing result")
                return
            real_commit(_commit_of(item) or str(item.get("commit") or ""))
            if require_status and not row_status(item):
                add(9, "real models: missing result")
        for rpath in real_files:
            text = rpath.read_text(encoding="utf-8")
            if rpath.suffix == ".txt":
                found_commit = False
                for m in re.finditer(r"(?mi)^\s*\"?(?:commit|Commit)\"?\s*[:=]\s*\"?([0-9a-fA-F]{7,40})\b", text):
                    found_commit = True
                    real_commit(m.group(1))
                if not found_commit:
                    add(9, "real models: missing commit")
                found_status = False
                for line in text.splitlines():
                    m = re.search(r"(?i)\b(?:result|status)\s*[:=]\s*(\S+)", line)
                    if m:
                        found_status = True
                        real_status(m.group(1))
                if not found_status:
                    add(9, "real models: missing result")
                continue
            try:
                whole = json.loads(text)
            except ValueError:
                whole = None
            if isinstance(whole, dict):
                real_row(whole, require_status=False)
                row_status(whole)
                continue
            if isinstance(whole, list):
                for item in whole:
                    real_row(item)
                continue
            for line in text.splitlines():
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except ValueError:
                    add(9, "real models: missing commit")
                    add(9, "real models: missing result")
                    continue
                real_row(item)
        if not statuses:
            add(9, "real models: missing result")
        elif any(s in ("fail", "failed", "failure", "error") or (s and s not in ("pass", "passed", "ok", "success", "not run", "not_run", "missing", "notrun") and "not run" not in s) for s in statuses):
            add(9, "real models: failed")
            real_line = "real models: fail"
        elif all(s in ("not run", "not_run", "missing", "notrun") or "not run" in s for s in statuses):
            real_line = "real models: not run"
        elif all(s in ("pass", "passed", "ok", "success") for s in statuses) or ( any(s in ("pass", "passed", "ok", "success") for s in statuses)
                and all(s in ("pass", "passed", "ok", "success", "not run", "not_run", "missing", "notrun") or "not run" in s for s in statuses)):
            real_line = "real models: pass"
        else:
            add(9, "real models: failed")
            real_line = "real models: fail"
        if real_unverified:
            add(9, "real models: not verified")
            real_line = "real models: not verified"
    ordered = []
    for step in sorted(errors_by_step):
        for msg in errors_by_step[step]:
            ordered.append(f"step {step}: {msg}")
    return ordered, candidate, pkg, crit, due_lines, pending_lines, not_due_lines, real_line, loaded, stage_dir
def _stage_report_tail(lines, root, stage, stage_dir, candidate, pkg, crit, due_lines, pending_lines, not_due_lines, real_line, loaded):
    lines.append(real_line)
    ga = _audit_mod()
    if ga:
        lines.extend(ga.report_lines(root, stage, stage_dir, candidate, loaded.get("audit.json", (None, ""))[0]))
    for item in not_due_lines:
        lines.append(f"not due: {item}")
    all_ux = set(UX_BY_STAGE.get("B", []))
    due_ux = set(UX_BY_STAGE.get(stage, []))
    for key in sorted(all_ux - due_ux):
        lines.append(f"not due: {key}")
    seen_due = set()
    for jid, row in due_lines:
        if jid in seen_due:
            continue
        seen_due.add(jid)
        lines.append( f"due: commit={_commit_of(row) or candidate} package={row.get('package') or pkg} "
            f"criteria={row.get('criteria') or crit} step={row.get('step') or '9'} id={jid} status=pass"
        )
    seen_pending = set()
    for jid, row in pending_lines:
        if jid in seen_pending:
            continue
        seen_pending.add(jid)
        lines.append( f"pending: commit={_commit_of(row) or candidate} package={row.get('package') or pkg} "
            f"criteria={row.get('criteria') or crit} step={row.get('step') or '9'} id={jid} status=not run"
        )
    not_run_seen = set()
    def add_not_run(label, authorized="false", disclosed="true"):
        key = (label, str(authorized).lower(), str(disclosed).lower())
        if key in not_run_seen:
            return
        not_run_seen.add(key)
        lines.append(f"not_run: {label} (authorized {str(authorized).lower()}, disclosed {str(disclosed).lower()})")
    for meta_path in sorted(stage_dir.glob("step9-*.meta.json")):
        meta = _meta_load(meta_path)
        if isinstance(meta, dict) and str(meta.get("status") or "").strip().lower() in ("not_run", "not run"):
            name = meta_path.name.replace(".meta.json", "")
            label = meta.get("suite") or ("J16" if "j16" in name.lower() else name)
            add_not_run(label, meta.get("authorized", False), meta.get("disclosed", False))
    for name in ("judge-all.json",):
        doc, _ = loaded.get(name, (None, ""))
        if isinstance(doc, dict):
            suites = doc.get("suites") if isinstance(doc.get("suites"), dict) else {}
            reg = suites.get("regression") if isinstance(suites, dict) else None
            if isinstance(reg, dict) and str(reg.get("result", reg.get("status")) or "").strip().lower() in ( "not run", "not_run", "missing"):
                add_not_run("regression", reg.get("authorized", False), reg.get("disclosed", False))
            for entry in doc.get("not_run") or []:
                if isinstance(entry, dict) and entry.get("question"):
                    add_not_run(str(entry.get("question")), entry.get("authorized", False), entry.get("disclosed", False))
    for sysname in ("linux.json", "macos.json", "windows.json"):
        doc, _ = loaded.get(sysname, (None, ""))
        if not isinstance(doc, dict):
            continue
        for entry in doc.get("not_run") or []:
            if isinstance(entry, dict):
                add_not_run(f"{entry.get('scene', '')}/{entry.get('case', '')}".strip("/"), entry.get("authorized", False), entry.get("disclosed", False))
        scenes = doc.get("scenes") if isinstance(doc.get("scenes"), dict) else {}
        for sid, status in scenes.items():
            if isinstance(status, dict) and str(status.get("status") or "").strip().lower() in ("not run", "not_run"):
                add_not_run(str(sid), status.get("authorized", False), status.get("disclosed", False))
    return lines


def stage_report(root, stage):
    root = pathlib.Path(root)
    errors, candidate, pkg, crit, due_lines, pending_lines, not_due_lines, real_line, loaded, stage_dir = _stage_result_errors(root, stage)
    if errors:
        return errors, None
    lines = [ "Result: pass", f"Commit: {candidate}", f"Candidate: {candidate}", f"Batch: {stage}", f"Package: {pkg}", f"Criteria: {crit}", ]
    for step in range(1, 11):
        parts = []
        if step == 1:
            names = ["linux.json", "macos.json", "windows.json"]
        elif step in STAGE_FILES:
            names = list(STAGE_FILES[step])
            if step == 3 and _due(stage, "2A"):
                names.append("daily.json")
        elif step == 8:
            names = []
        elif step == 9:
            names = [f"finish-{stage}.json", "judge-all.json"]
            if (stage_dir / "jobs.json").is_file():
                names.append("jobs.json")
        elif step == 10:
            names = []
        else:
            names = []
        for name in names:
            path = stage_dir / name
            if not path.is_file() and name not in loaded:
                continue
            doc, _ = loaded.get(name, _load_result(path))
            run = ""
            art = ""
            if isinstance(doc, dict):
                run = str(doc.get("run") or doc.get("run_id") or "")
                if run:
                    run = f" run {run}"
                if doc.get("artifact"):
                    art = f" artifact {doc.get('artifact')}"
            parts.append(f"{name}{run}{art}")
        if step in (8, 10):
            reviews = sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md"))
            for p in reviews:
                parts.append(str(p.relative_to(root)))
        if parts:
            lines.append(f"step {step}: " + "; ".join(parts))
    lines = _stage_report_tail(lines, root, stage, stage_dir, candidate, pkg, crit, due_lines, pending_lines, not_due_lines, real_line, loaded)
    out = root / "docs" / "gates" / f"{stage}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [], out
def _git(root, *args, timeout=30):
    try:
        proc = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None, b""
    if proc.returncode != 0:
        return proc.returncode, b""
    return 0, proc.stdout
def _git_text(root, *args):
    rc, out = _git(root, *args)
    if rc != 0:
        return None
    return out.decode("utf-8", "replace")
def packaged_paths(root, ref):
    text = _git_text(root, "ls-tree", "-r", "--name-only", ref)
    if text is None:
        return None
    out = []
    for name in text.splitlines():
        if not name:
            continue
        if any(name.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
            continue
        if pathlib.Path(name).name in EXCLUDED_FILES:
            continue
        out.append(name)
    return sorted(out)
def tree_digest(root, ref):
    paths = packaged_paths(root, ref)
    if paths is None:
        return None
    out = {}
    for name in paths:
        rc, data = _git(root, "cat-file", "-p", f"{ref}:{name}")
        if rc != 0:
            return None
        out[name] = hashlib.sha256(data).hexdigest()
    return out
def digest_lines(root, ref):
    dig = tree_digest(root, ref)
    if dig is None:
        return None
    return [f"{dig[name]}  {name}" for name in sorted(dig)]
def _has_commit(root, sha):
    rc, _ = _git(root, "cat-file", "-e", f"{sha}^{{commit}}")
    return rc == 0
def _ensure_commit(root, repo, sha):
    if not sha:
        return False, "no commit"
    if _has_commit(root, sha):
        return True, ""
    reasons = []
    for args in (["fetch", "--no-tags", "origin", sha], ["fetch", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*"]):
        try:
            proc = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            reasons.append(f"{' '.join(args)}: {exc}")
            continue
        if proc.returncode == 0 and _has_commit(root, sha):
            return True, ""
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        reasons.append(f"git {' '.join(args)}: exit {proc.returncode}" + (f": {detail[-1][:200]}" if detail else ""))
    return False, "; ".join(reasons) or "commit is not reachable after fetch"
def _gate_candidate(root, stage):
    gate_doc = pathlib.Path(root) / "docs" / "gates" / f"{stage}.md"
    if not gate_doc.is_file():
        return None, None
    text = gate_doc.read_text(encoding="utf-8")
    cand = ""
    for pattern in (r"(?m)^\s*Candidate\s*:\s*([0-9a-fA-F]{7,40})\s*$", r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$"):
        mm = re.search(pattern, text)
        if mm:
            cand = mm.group(1).strip()
            break
    if not cand:
        mm = re.search(r"[0-9a-fA-F]{40}", text)
        if mm:
            cand = mm.group(0)
    return cand, text
def _branch_contains(root, repo, branch, commit):
    data = _gh_api(root, f"compare/{branch}...{commit}")
    if isinstance(data, dict):
        return str(data.get("status") or "") in ("identical", "behind")
    rc, _ = _git(root, "merge-base", "--is-ancestor", commit, f"refs/heads/{branch}")
    if rc == 0:
        return True
    rc, _ = _git(root, "merge-base", "--is-ancestor", commit, f"refs/remotes/origin/{branch}")
    return rc == 0
def _expected_gate_app(root):
    plan = pathlib.Path(root) / "tools" / "soak" / "plan.toml"
    if not plan.is_file():
        return None
    try:
        data = _toml(plan)
    except Exception:
        return None
    for key in ("gate_app", "session_app", "real_clock_app", "clock_app"):
        value = data.get(key)
        if isinstance(value, dict):
            value = value.get("id") or value.get("app_id") or value.get("login") or value.get("slug")
        if value:
            return value
    return None
def _accepted_status(item, expected_app):
    if not isinstance(item, dict):
        return False
    if str(item.get("state") or "").lower() != "success":
        return False
    creator = item.get("creator") if isinstance(item.get("creator"), dict) else {}
    app = item.get("app") if isinstance(item.get("app"), dict) else {}
    login = str(creator.get("login") or "")
    cid = str(creator.get("id") or "")
    app_id = str(app.get("id") or item.get("app_id") or "")
    app_slug = str(app.get("slug") or "")
    app_login = f"{app_slug}[bot]" if app_slug else ""
    typ = str(creator.get("type") or "").lower()
    if expected_app is not None:
        wanted = str(expected_app)
        plain_login = login[:-5] if login.endswith("[bot]") else login
        if wanted in (cid, app_id, login, app_slug, app_login, plain_login):
            return True
        return False
    bots = {login, app_login}
    if not any(bots):
        return False
    if "github-actions[bot]" in bots or any(b in ("dependabot[bot]", "cubic-dev-ai[bot]") for b in bots):
        return False
    return any(re.fullmatch(r"[a-z0-9][a-z0-9-]*-session\[bot\]", b) for b in bots if b)
def _real_clock_ok(root, commit, gate_cand, version, patch, major, minor, errors):
    require_clock = False
    if (major, minor) == (0, 4):
        releases, rerr = _gh_api_result(root, "releases?per_page=100")
        tags = []
        if isinstance(releases, list):
            for rel in releases:
                if isinstance(rel, dict) and rel.get("tag_name"):
                    tags.append(str(rel.get("tag_name")))
        if version == "0.4.0":
            require_clock = True
        else:
            lower = []
            for t in tags:
                mm = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", t)
                if mm and (int(mm.group(1)), int(mm.group(2))) == (0, 4):
                    lower.append(int(mm.group(3)))
            if not lower or all(x >= patch for x in lower):
                require_clock = True
    if not require_clock:
        return
    status_commit = gate_cand if version == "0.4.0" else commit
    statuses, serr = _gh_api_result(root, f"commits/{status_commit}/statuses?per_page=100")
    if serr:
        errors.append("no two real days on this build yet")
        return
    expected_app = _expected_gate_app(root)
    latest = None
    if isinstance(statuses, list):
        items = [x for x in statuses if isinstance(x, dict) and x.get("context") == "gate/real-clock"]
        if any(x.get("created_at") for x in items):
            items.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
        if items:
            latest = items[0]
    if latest is None or not _accepted_status(latest, expected_app):
        errors.append("no two real days on this build yet")
def gate_passed_errors(root, stage, commit, repo=None):
    root = pathlib.Path(root)
    repo = repo or _repo_name(root)
    errors = []
    gate_doc = root / "docs" / "gates" / f"{stage}.md"
    if not gate_doc.is_file():
        errors.append(f"no docs/gates/{stage}.md")
        return errors
    text = gate_doc.read_text(encoding="utf-8", errors="replace")
    cand, _ = _gate_candidate(root, stage)
    if not cand:
        errors.append(f"no candidate in docs/gates/{stage}.md")
        return errors
    result_m = re.search(r"(?m)^\s*Result\s*:\s*(\S+)\s*$", text)
    result_val = result_m.group(1).strip().lower() if result_m else ""
    if result_val != "pass":
        errors.append(f"docs/gates/{stage}.md: result is {result_val or 'missing'}")
        return errors
    batch_m = re.search(r"(?m)^\s*Batch\s*:\s*(\S+)\s*$", text)
    if batch_m and batch_m.group(1).strip() != stage:
        errors.append(f"docs/gates/{stage}.md: batch is {batch_m.group(1).strip()}")
        return errors
    for e in report_step_errors(text, f"docs/gates/{stage}.md"):
        errors.append(e)
    ok_fetch, fetch_reason = _ensure_commit(root, repo, cand)
    if not ok_fetch:
        errors.append(f"cannot fetch candidate {cand}: {fetch_reason}")
    before = tree_digest(root, cand) if ok_fetch else None
    after = tree_digest(root, commit)
    if before is None or after is None:
        errors.append(f"cannot compare {cand} with {commit}")
    else:
        changed = sorted(set(before) ^ set(after) | {p for p in set(before) & set(after) if before[p] != after[p]})
        for path in changed:
            errors.append(f"changed after the gate: {path}")
    return errors
def release_errors(root, tag, commit, repo=None):
    root = pathlib.Path(root)
    repo = repo or _repo_name(root)
    errors = []
    parsed = _parse_tag(tag)
    if parsed is None:
        return [f"bad tag {tag}"]
    major, minor, patch = parsed
    version = f"{major}.{minor}.{patch}"
    stage = gate_stage_for_tag(tag)
    if stage is None:
        if (major, minor) in ((0, 0), (0, 1)):
            return errors
        errors.append(f"unknown version {version}: no batch gate mapping")
        return errors
    for path in sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md")):
        errors.extend(_review_file_errors(path))
    if patch > 0:
        branch = f"release/{major}.{minor}"
        on_branch = _branch_contains(root, repo, branch, commit)
        on_main = _branch_contains(root, repo, "main", commit)
        if not on_branch or on_main:
            errors.append((f"{version} must come from release/{major}.{minor}: main already has half of the next version"))
    gate_errs = gate_passed_errors(root, stage, commit, repo)
    if patch == 0:
        errors.extend(gate_errs)
    else:
        errors.extend(e for e in gate_errs if not e.startswith("changed after the gate: ") and not e.startswith("cannot fetch candidate ")
                      and not e.startswith("cannot compare "))
    cand, _ = _gate_candidate(root, stage)
    if not cand:
        return errors
    reviews = sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md"))
    parsed = [_parse_review(_read_acceptance(p)[0] or "", p) for p in reviews]
    rel_errors, _section_errors = _acceptance_errors(root, stage, cand, parsed, False)
    errors.extend(rel_errors)
    _real_clock_ok(root, commit, cand, version, patch, major, minor, errors)
    return errors
DRILL_FILES = { "1": ("P15-X27", "tests/consumer/tests/doors.rs"), "2A": ("P15-B29", "tests/consumer/tests/extra.rs"),
    "2B": ("P15-X28", "tests/consumer/tests/files_2b.rs"),
    "3": ("P15-X29", "tests/consumer/tests/outside_3.rs"),
    "4": ("P15-X30", "tests/consumer/tests/channel_4.rs"),
}

def _acceptance_errors(root, stage, candidate, reviews, batch_mode):
    out = []
    missing = f"no acceptance for batch {stage}" if batch_mode else "no acceptance for this commit"
    if not reviews:
        return [missing], []
    issue, issue_err = _issue_lookup(root, stage, candidate)
    if issue_err:
        return [issue_err], []
    if issue is None:
        return [f"no acceptance issue for batch {stage}" if batch_mode else missing], []
    expected_round = issue.get("round") if isinstance(issue, dict) else None
    expected_token = (issue.get("token") if isinstance(issue, dict) else "") or ""
    if expected_round is None:
        out.append("acceptance issue has no round")
    if not expected_token:
        out.append("acceptance issue has no token")
    if expected_round is None or not expected_token:
        return out, []
    same = [r for r in reviews if r["commit"] and candidate and (candidate.startswith(r["commit"]) or r["commit"] == candidate)]
    if not same:
        return out + ["acceptance is for another commit" if batch_mode else missing], []
    current = []
    round_matches = []
    report_errors = []
    token_bad = False
    for r in same:
        if not r.get("round_explicit"):
            out.append(f"{r.get('path_str', 'review')}: acceptance review has no round")
        if r["round"] != expected_round:
            continue
        round_matches.append(r)
        for e in report_step_errors(r["text"], r.get("path_str", "review")):
            if e not in report_errors:
                report_errors.append(e)
        if not r["token"] or r["token"] != expected_token:
            token_bad = True
            continue
        current.append(r)
    if token_bad:
        out.append("token does not match the issue")
    if not round_matches or not current:
        if not report_errors:
            out.append(missing)
        return out + report_errors, []
    verdicts = {r["result"] for r in current}
    if len(current) > 1 and (len(verdicts) > 1 or "fix-first" in verdicts):
        out.append("two verdicts for one commit: the worst counts")
    elif any(r["result"] == "fix-first" or r["result"] not in ("pass",) for r in current):
        if batch_mode:
            out.append("acceptance says fix-first")
        elif "fix-first" in verdicts:
            out.append(missing)
        else:
            non = [r["result"] for r in current if r["result"] != "pass"]
            out.append(f"acceptance says {non[0] or 'missing'}")
    else:
        failed = []
        for r in current:
            checks = _sections_ok(r["text"], root=root, stage=stage, candidate=candidate)
            failed.extend(name for name, ok in checks.items() if not ok)
        if batch_mode:
            return out + report_errors, failed
        if failed:
            out.append(missing)
    return out + report_errors, []

from gate_ci import BIG, B_ONLY_SCENES, EXCLUDED_FILES, EXCLUDED_PREFIXES, GATE_SELFTEST_CLASSES, GATE_STAGE_BY_VERSION, JOBS_PARITY, J_DUE_COUNTS, PACKAGES, PROGRESSIVE_ROWS, REAL_EVIDENCE_FILES, RESULT_LABELS, SKIP_PARITY, SMALL, STAGES_ORDER, STAGE_FILES, STAGE_RANK, UX_BY_STAGE, _AUDIT_MOD, _audit_mod, _display_name, _eval_runner, _github_expressions, _has_secret_usage, _if_value, _job_blocks, _job_matrix_oses, _job_parts, _live_guard, _main_guarded, _nightly_jobs, _parity_inspect, _parse_tag, _parse_yaml_list, _run_contains, _secret_names, _steps, _strip_yaml_comments, _toml, assign_slots, check_jobs_run, ci_jobs, compare_exports, compare_hosted, feature_tree, main_proof_errors, nextest_fail_fast_errors, normalize_ci, provenance_errors, requeue_after_removal, route_table, run_nextest, secrets_reachable, testkit_errors, unchanged_errors, watch_offline
from gate_plan import JUDGE_V1_SAMPLE, _BOOTSTRAP_CACHE, _REPO_OVERRIDE, _artifact_id, _bootstrap_module, _ca_manifest, _commit_of, _due, _due_scenes, _field_valid, _fn_matches, _gh, _gh_api, _gh_api_result, _gh_bytes, _is_pass, _issue_lookup, _items_of, _jobs_due, _judge_due, _load_artifacts_mapping, _load_result, _meta_common, _meta_json_text, _meta_load, _meta_raw_text, _model_recorded, _normalize_model, _parse_review, _parse_slowdown, _prog_matches, _progressive_due, _read_acceptance, _repo_name, _review_file_errors, _section_value, _sections_ok, _session_record_for, _stage_index, _stage_review_cards, _step_for_name, _task_cards, _validate_jobs, _validate_jobs_rows, _validate_judge, gate_stage_for_tag, job_manifest, progressive_manifest, report_step_errors, set_repo_override
from gate_steps1 import _ca_marker_states, _entries_state, _ev_step1, _ev_step2, _ev_step3, _ev_step4, _ev_step5, _ev_step6, _ev_step7, _parse_test_log, _parse_test_log_entries, _progressive_raw_states, _raw_stage_evidence, _raw_text_status, _scene_due_cases
from gate_steps2 import _disclosed_suites, _ev_pending_gate, _ev_step9, _mutant_critical, _mutant_verdict_errors, _no_mutants_messages, _not_run_disclosure, _parse_finish_runs, _raw_row_passed, _verdicts_doc, _verdicts_entries, _verdicts_map, fin_run_pass
from gate_cli import _expand_tokens, _last_nightly_segment, _parse_duration_seconds, _print_errors, _record_not_run, _record_note_value, _record_notes, _run_recorded, _utc_now, artifact_id_command, cheap_steps_errors, due_python_command, main, outer_eval_lines, record_command, selftest_command, session_record_command
