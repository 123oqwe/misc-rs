import hashlib
import io
import json
import pathlib
import re
import zipfile
from gate_ci import (RESULT_LABELS, STAGE_FILES, UX_BY_STAGE, _audit_mod, _toml
)
from gate_plan import (_artifact_id, _commit_of, _due, _gh_api_result, _gh_bytes, _is_pass, _items_of,
    _judge_due, _load_artifacts_mapping, _load_result, _meta_load, _not_run_disclosure, _parse_slowdown,
    _step_for_name, _validate_jobs
)
from gate_steps2 import (_mutant_verdict_errors
)

def _stage_merge_raw(stage_dir, candidate, loaded, due_scenes, raw_docs, raw_errors, raw_not_due, add, not_due_lines):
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

def _stage_check_common(stage_dir, raw_docs, loaded, candidate, add, step, filename, label):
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

def _stage_step2(docs, add):
    doc = docs[0] if docs else None
    if doc is None:
        return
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

def _stage_step3(root, stage, stage_dir, raw_docs, loaded, candidate, add, not_due_lines, docs):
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

def _stage_step4(root, stage, stage_dir, candidate, names, docs, add):
    ga = _audit_mod()
    strict = bool(ga and ga.strict_mode(root, stage_dir, docs[0] if docs else None))
    for doc, name in zip(docs, names):
        if doc is None:
            continue
        label = RESULT_LABELS.get(name, pathlib.Path(name).stem)
        if strict:
            for msg in ga.step4_errors(root, stage_dir, stage, candidate, doc)[0]:
                add(4, msg)
        if "result" not in doc or not _is_pass(doc.get("result")):
            add(4, str(doc.get("message") or doc.get("result") or f"{label}: result: no result"))
        if "faults" not in doc or not _is_pass(doc.get("faults")):
            add(4, f"faults: {doc.get('faults') if 'faults' in doc else 'no result'}")
        if strict: continue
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

def _stage_step5(docs, add):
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

def _stage_step6(root, stage, docs, add):
    doc = docs[0] if docs else None
    if doc is not None:
        if "result" not in doc or not _is_pass(doc.get("result")):
            add(6, str(doc.get("message") or doc.get("result") or "result: no result"))
        if "survivors" not in doc or not isinstance(doc.get("survivors"), list):
            add(6, "mutants: missing survivors list")
        else:
            for e in _mutant_verdict_errors(root, stage, doc.get("survivors")):
                add(6, e)

def _stage_step7(stage, docs, add):
    doc = docs[0] if docs else None
    if doc is None:
        return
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

def _stage_validate_steps(root, stage, stage_dir, raw_docs, loaded, candidate, add, not_due_lines):
    for step in range(2, 8):
        names = list(STAGE_FILES[step])
        step_docs = []
        for name in names:
            doc = _stage_check_common(stage_dir, raw_docs, loaded, candidate, add, step, name,
                                      RESULT_LABELS.get(name, pathlib.Path(name).stem))
            step_docs.append(doc)
        if step == 2:
            _stage_step2(step_docs, add)
        elif step == 3:
            _stage_step3(root, stage, stage_dir, raw_docs, loaded, candidate, add, not_due_lines, step_docs)
        elif step == 4:
            _stage_step4(root, stage, stage_dir, candidate, names, step_docs, add)
        elif step == 5:
            _stage_step5(step_docs, add)
        elif step == 6:
            _stage_step6(root, stage, step_docs, add)
        elif step == 7:
            _stage_step7(stage, step_docs, add)

def _stage_finish_check(stage_dir, stage, candidate, raw_docs, loaded, add):
    if stage not in ("A", "B"):
        finish_name = f"finish-{stage}.json"
        finish_doc = _stage_check_common(stage_dir, raw_docs, loaded, candidate, add, 9, finish_name, f"finish-{stage}")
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

def _stage_judge_check(stage_dir, stage, candidate, root, raw_docs, loaded, add):
    judge_doc = _stage_check_common(stage_dir, raw_docs, loaded, candidate, add, 9, "judge-all.json", "judge-all")
    if judge_doc is not None:
        for e in _validate_judge(judge_doc, stage, candidate, "judge-all", root):
            add(9, e)
    return judge_doc


def _stage_artifacts_map(stage_dir, add):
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
    return artifacts_mapping

def _artifact_zip(root, repo, zip_cache, art_id):
    if art_id in zip_cache:
        return zip_cache[art_id]
    data, err = _gh_bytes(root, ["api", f"repos/{repo}/actions/artifacts/{art_id}/zip"])
    if data is None:
        zip_cache[art_id] = (None, err)
    else:
        zip_cache[art_id] = (data, "")
    return zip_cache[art_id]

def _artifact_meta(root, artifact_meta_cache, art_id):
    if art_id in artifact_meta_cache:
        return artifact_meta_cache[art_id]
    art, err = _gh_api_result(root, f"actions/artifacts/{art_id}")
    artifact_meta_cache[art_id] = (art, err)
    return art, err

def _artifact_content_ok(root, repo, stage_dir, aid, rel, path, hexd, zip_cache, add):
    zdata, zerr = _artifact_zip(root, repo, zip_cache, aid)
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
                    if hashlib.sha256(content).hexdigest() == hashlib.sha256(path.read_bytes()).hexdigest():
                        ok = True
        except Exception:
            ok = False
    return ok

def _stage_verify_one(root, stage_dir, stage, repo, candidate, rel, path, loaded, expected_artifact_name,
                      artifact_meta_cache, zip_cache, run_cache, add):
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
        return False
    if not repo:
        add(step, f"artifact {aid}: repository is not configured")
        return False
    art, err = _artifact_meta(root, artifact_meta_cache, aid)
    if err or not isinstance(art, dict) or not art:
        add(step, f"artifact {aid}: query failed" + (f": {err}" if err else ""))
        return False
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
        return False
    hexd = digest.split(":", 1)[1] if digest.startswith("sha256:") else digest
    local = hashlib.sha256(path.read_bytes()).hexdigest()
    if local == hexd:
        return file_ok
    ok = _artifact_content_ok(root, repo, stage_dir, aid, rel, path, hexd, zip_cache, add)
    if not ok:
        add(step, f"{rel} does not match artifact {aid}")
    return ok and file_ok

def _stage_evidence_verify(root, stage_dir, stage, repo, candidate, loaded, artifacts_mapping, add):
    artifact_meta_cache = {}
    zip_cache = {}
    run_cache = {}
    expected_artifact_name = f"gate-{stage}"
    evidence = []
    if stage_dir.is_dir():
        for path in sorted(stage_dir.rglob("*")):
            if path.is_file() and path.name != "artifacts.json":
                rel = str(path.relative_to(stage_dir)).replace("\\", "/")
                evidence.append((rel, path))
    real_verified = set()
    for rel, path in evidence:
        if _stage_verify_one(root, stage_dir, stage, repo, candidate, rel, path, loaded, expected_artifact_name,
                             artifact_meta_cache, zip_cache, run_cache, add):
            real_verified.add(rel)
    return real_verified

def _real_commit(value, candidate, commits, add):
    if not value:
        add(9, "real models: missing commit")
        return
    commits.append(value)
    if candidate and value != candidate:
        add(9, "real models: result is for another commit")

def _real_status(value, statuses, add):
    s = "" if value is None else str(value).strip().lower()
    if not s:
        add(9, "real models: missing result")
        return
    statuses.append(s)

def _real_row_status(item, statuses, add):
    found = False
    for key in ("result", "status"):
        if key in item:
            found = True
            _real_status(item.get(key), statuses, add)
    for key in ("runs", "results"):
        val = item.get(key)
        if isinstance(val, list):
            for sub in val:
                found = True
                if isinstance(sub, dict):
                    _real_status(sub.get("status", sub.get("result")), statuses, add)
                else:
                    _real_status(sub, statuses, add)
    return found

def _real_row(item, candidate, commits, statuses, add, require_status=True):
    if not isinstance(item, dict):
        add(9, "real models: missing commit")
        add(9, "real models: missing result")
        return
    _real_commit(_commit_of(item) or str(item.get("commit") or ""), candidate, commits, add)
    if require_status and not _real_row_status(item, statuses, add):
        add(9, "real models: missing result")

def _real_parse_file(rpath, candidate, commits, statuses, add):
    text = rpath.read_text(encoding="utf-8")
    if rpath.suffix == ".txt":
        found_commit = False
        for m in re.finditer(r"(?mi)^\s*\"?(?:commit|Commit)\"?\s*[:=]\s*\"?([0-9a-fA-F]{7,40})\b", text):
            found_commit = True
            _real_commit(m.group(1), candidate, commits, add)
        if not found_commit:
            add(9, "real models: missing commit")
        found_status = False
        for line in text.splitlines():
            m = re.search(r"(?i)\b(?:result|status)\s*[:=]\s*(\S+)", line)
            if m:
                found_status = True
                _real_status(m.group(1), statuses, add)
        if not found_status:
            add(9, "real models: missing result")
        return
    try:
        whole = json.loads(text)
    except ValueError:
        whole = None
    if isinstance(whole, dict):
        _real_row(whole, candidate, commits, statuses, add, require_status=False)
        _real_row_status(whole, statuses, add)
        return
    if isinstance(whole, list):
        for item in whole:
            _real_row(item, candidate, commits, statuses, add)
        return
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            add(9, "real models: missing commit")
            add(9, "real models: missing result")
            continue
        _real_row(item, candidate, commits, statuses, add)

def _stage_real_models(stage_dir, candidate, real_verified, add):
    real_line = "real models: not run"
    real_files = [stage_dir / name for name in ("real.json", "real.jsonl", "real.txt") if (stage_dir / name).is_file()]
    real_unverified = [p.name for p in real_files if p.name not in real_verified]
    if real_files:
        commits = []
        statuses = []
        for rpath in real_files:
            _real_parse_file(rpath, candidate, commits, statuses, add)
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
    return real_line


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

def _validate_judge(doc, stage, candidate, label, root=None):
    errors = []
    if not isinstance(doc, dict):
        return [f"{label}: no result"]
    if doc.get("format") != "judge-v1":
        return [f"{label}: judge-all.json is not judge-v1"]
    jc = _commit_of(doc)
    if candidate and jc != candidate:
        errors.append(f"{label}: result is for another commit")
    if doc.get("result") is not None and not _is_pass(doc.get("result")):
        errors.append(f"{label}: {doc.get('message') or doc.get('result')}")
    allowed_stage = {str(stage)} | ({"5"} if stage in ("A", "B") else set())
    raw_stage = doc.get("stage")
    if raw_stage is None or (isinstance(raw_stage, str) and not raw_stage.strip()):
        errors.append(f"{label}: missing stage")
    elif str(raw_stage).strip() not in allowed_stage:
        errors.append(f"{label}: result is for another batch")
    if not str(doc.get("package") or "").strip():
        errors.append(f"{label}: missing package")
    if not str(doc.get("criteria") or "").strip():
        errors.append(f"{label}: missing criteria")
    suites = doc.get("suites")
    if not isinstance(suites, dict):
        suites = {}
    reg = suites.get("regression")
    counts, required = _judge_due(root, stage)
    expected_n = counts.get("regression", 32)
    reg_unauth = (isinstance(reg, dict) and str(reg.get("result", reg.get("status")) or "").strip().lower() in ("not run", "not_run", "missing")
                  and reg.get("authorized") is False
                  and _not_run_disclosure(root, reg, ("regression",)))
    if reg is None:
        errors.append(f"{label}: regression: no result")
    elif reg_unauth:
        pass
    else:
        questions = reg.get("questions") if isinstance(reg, dict) else reg
        if not isinstance(questions, dict) or len(questions) == 0:
            errors.append(f"{label}: regression: 0 rows")
        else:
            if len(questions) != expected_n:
                errors.append(f"{label}: regression: missing rows")
            wrong = 0
            whole_failed = False
            not_run_entries = doc.get("not_run") or []
            disclosed_map = {}
            if isinstance(not_run_entries, list):
                for e in not_run_entries:
                    if isinstance(e, dict) and e.get("question"):
                        disclosed_map[str(e.get("question"))] = e
            for qid, runs in questions.items():
                if not isinstance(runs, list) or len(runs) != 3:
                    errors.append(f"{label}: regression: {qid}: missing runs")
                    continue
                statuses = [str(x).strip().lower() if not isinstance(x, dict) else str(x.get("status", "")).strip().lower() for x in runs]
                if all(s in ("not run", "not_run", "missing") for s in statuses):
                    entry = disclosed_map.get(str(qid))
                    if (not entry or entry.get("authorized") is not False or not _not_run_disclosure(root, entry, ("regression", str(qid)))):
                        errors.append(f"{label}: regression: {qid}: failure rewritten as not run")
                    continue
                if any(s in ("not run", "not_run", "missing") for s in statuses):
                    errors.append(f"{label}: regression: {qid}: failure rewritten as not run")
                    continue
                fails = sum(1 for s in statuses if s != "pass" and s not in ("passed", "ok", "success"))
                wrong += fails
                if fails == 3:
                    whole_failed = True
            if wrong > 3:
                errors.append(f"{label}: regression: below the line")
            if whole_failed:
                errors.append(f"{label}: regression: a whole question failed")
    reg_entries = None
    src = None
    if root is not None:
        try:
            src = _toml(pathlib.Path(root) / "evals" / "lines.toml")
        except Exception:
            src = None
    for name in required:
        entries = None
        if isinstance(src, dict) and isinstance(src.get(name), dict):
            entries = src[name].get("entries")
        keys = [f"{name}.{e}" for e in entries] if isinstance(entries, list) and entries else [name]
        for k in keys:
            if k not in suites:
                errors.append(f"{label}: {k}: no result")
                continue
            v = suites.get(k)
            if isinstance(v, dict):
                status = v.get("result", v.get("status"))
                if status is None:
                    errors.append(f"{label}: {k}: no result")
                elif _is_pass(status):
                    continue
                elif (str(status).strip().lower() in ("not run", "not_run", "missing") and v.get("authorized") is False and _not_run_disclosure(root, v, (k, name))):
                    continue
                else:
                    errors.append(f"{label}: {k}: {v.get('message') or status}")
            else:
                if not _is_pass(v):
                    errors.append(f"{label}: {k}: {v or 'no result'}")
    return errors

def _stage_jobs_check(stage_dir, stage, candidate, root, raw_docs, loaded, judge_doc, add):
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
    return due_lines, pending_lines, pkg, crit
