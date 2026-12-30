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
def _utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def _parse_duration_seconds(value):
    if value in (None, ""):
        return None
    m = re.fullmatch(r"(\d+)\s*([smh]?)", str(value).strip())
    if not m:
        raise ValueError(f"bad duration {value}")
    n = int(m.group(1))
    unit = m.group(2) or "s"
    return n * {"s": 1, "m": 60, "h": 3600}[unit]
def _record_note_value(value):
    if value == "true":
        return True
    if value == "false":
        return False
    return value
def _expand_tokens(tokens, mapping):
    out = []
    for token in tokens:
        text = str(token)
        for key, val in mapping.items():
            text = text.replace("{" + key + "}", str(val))
        out.append(text)
    return out
def _run_recorded(argv, stage_dir, base_name, step, commit, run_id, timeout_seconds,
                  notes, token_map, split=False):
    raw_name = base_name + ".raw.log"
    meta_name = base_name + ".meta.json"
    expanded = _expand_tokens(argv, token_map)
    start = _utc_now()
    timed_out = False
    out = b""
    combined = b""
    rc = 127
    try:
        if split:
            proc = subprocess.Popen(expanded, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, start_new_session=True)
            out_chunks, err_chunks, merged = [], [], []
            lock = threading.Lock()
            def pump(stream, dest):
                while True:
                    chunk = os.read(stream.fileno(), 4096)
                    if not chunk:
                        break
                    with lock:
                        dest.append(chunk)
                        merged.append(chunk)
            threads = [threading.Thread(target=pump, args=(proc.stdout, out_chunks), daemon=True),
                       threading.Thread(target=pump, args=(proc.stderr, err_chunks), daemon=True)]
        else:
            proc = subprocess.Popen(expanded, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
            out_chunks = []
            def pump(stream, dest):
                while True:
                    chunk = stream.read(4096)
                    if not chunk:
                        break
                    dest.append(chunk)
            threads = [threading.Thread(target=pump, args=(proc.stdout, out_chunks), daemon=True)]
        for t in threads:
            t.start()
        try:
            rc = proc.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, 15)
            except Exception:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                try:
                    os.killpg(proc.pid, 9)
                except Exception:
                    pass
                proc.wait()
            rc = 124
        for t in threads:
            t.join(timeout=2)
        out = b"".join(out_chunks)
        combined = b"".join(merged) if split else out
    except OSError as exc:
        combined = str(exc).encode("utf-8", "replace")
        rc = 127
    end = _utc_now()
    stage_dir.mkdir(parents=True, exist_ok=True)
    stdout_name = base_name + ".stdout.log"
    (stage_dir / raw_name).write_bytes(combined)
    doc = { "commit": commit, "run": run_id, "step": step, "start": start, "end": end, "exit_code": rc, "command": " ".join(expanded), "raw": raw_name, "log": raw_name, }
    if split:
        (stage_dir / stdout_name).write_bytes(out)
        doc["stdout"] = stdout_name
    if timed_out:
        doc["timed_out"] = True
    for key, val in notes:
        key = str(key).replace("{" + "i" + "}", str(token_map.get("i", "")))
        key = key.replace("{" + "shard" + "}", str(token_map.get("shard", "")))
        value = str(val).replace("{" + "i" + "}", str(token_map.get("i", "")))
        value = value.replace("{" + "shard" + "}", str(token_map.get("shard", "")))
        value = value.replace("{" + "dir" + "}", str(token_map.get("dir", "")))
        doc[key] = _record_note_value(value)
    (stage_dir / meta_name).write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return doc
def _last_nightly_segment(root, target):
    root = pathlib.Path(root)
    for rel in ("target/nightly/segments.jsonl", "target/nightly/last-segment.json"):
        path = root / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            return None, "no earlier segment"
        rows = []
        if path.suffix == ".json":
            try:
                doc = json.loads(text)
            except ValueError as exc:
                return None, "no earlier segment"
            if isinstance(doc, dict) and isinstance(doc.get("segments"), list):
                rows = doc["segments"]
            elif isinstance(doc, dict):
                rows = [doc]
        else:
            for line in text.splitlines():
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except ValueError:
                    continue
                if isinstance(item, dict):
                    rows.append(item)
        end = ""
        for row in rows:
            if not isinstance(row, dict):
                continue
            status = str(row.get("status") or row.get("result") or "").strip().lower()
            if status and status not in ("pass", "passed", "ok", "success", "done", "complete", "completed"):
                continue
            value = row.get("to") or row.get("end") or row.get("commit") or row.get("head") or ""
            if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", value.strip()):
                end = value.strip()
        if end:
            return end, ""
        return None, "no earlier segment"
    rev = subprocess.run(["git", "rev-list", "--topo-order", "--max-count=50", target], cwd=str(root), capture_output=True, text=True)
    if rev.returncode != 0 or not rev.stdout.strip():
        return None, "no earlier segment"
    for sha in rev.stdout.splitlines():
        sha = sha.strip()
        if not sha:
            continue
        data, err = _gh_api_result(root, f"commits/{sha}/statuses?per_page=100")
        if err:
            return None, "no earlier segment"
        if not isinstance(data, list):
            continue
        for item in data:
            if (isinstance(item, dict) and item.get("context") == "mutants/rolled" and str(item.get("state") or "").strip().lower() == "success"):
                return sha, ""
    return None, "no earlier segment"
def _record_notes(args):
    notes = []
    for item in args.note or []:
        key, sep, value = str(item).partition("=")
        if not sep:
            continue
        notes.append((key, value))
    return notes

def _record_not_run(stage_dir, args, commit, run_id):
    name = args.name or f"step{args.step}"
    notes = _record_notes(args)
    stage_dir.mkdir(parents=True, exist_ok=True)
    meta_hint = {}
    names = [name, name.replace("step9-", "")]
    for key, value in notes:
        meta_hint[key] = _record_note_value(value)
        if key in ("suite", "suite_name"):
            names.append(str(value))
    if "j16" in name.lower():
        names.extend(["J16", "one_agent_or_a_team_on_the_same_money"])
    if args.disclosed is not None:
        disclosed_flag = args.disclosed == "true"
    else:
        disclosed_flag = _not_run_disclosure(".", meta_hint, names)
    doc = { "commit": commit, "run": run_id, "step": args.step, "start": _utc_now(), "end": _utc_now(), "status": "not_run",
        "authorized": (args.authorized == "true") if args.authorized is not None else False,
        "disclosed": disclosed_flag,
        "command": "not run",
    }
    for key, value in notes:
        doc[key] = _record_note_value(value)
    (stage_dir / f"{name}.meta.json").write_text( json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


def record_command(args):
    batch = os.environ.get("BATCH", "").strip()
    stage_dir = pathlib.Path(args.stage_dir) if args.stage_dir else None
    if stage_dir is None:
        if not batch or batch == "none":
            print("record needs BATCH or --dir", file=sys.stderr)
            return 2
        stage_dir = pathlib.Path("target") / "gate" / batch
    if not batch:
        batch = stage_dir.name
    commit = os.environ.get("GITHUB_SHA") or os.environ.get("GITHUB_COMMIT") or ""
    run_id = os.environ.get("GITHUB_RUN_ID") or ""
    if args.due_from:
        if batch in STAGES_ORDER and args.due_from in STAGES_ORDER:
            if STAGES_ORDER.index(batch) < STAGES_ORDER.index(args.due_from):
                print(f"not due before batch {args.due_from}")
                return 0
    for need in args.need:
        raw = str(need).replace("{batch}", batch)
        path, _sep, card = raw.rpartition(":")
        if not _sep:
            path, card = raw, ""
        if not pathlib.Path(path).exists():
            print(f"没有 {path}，等 {card}")
            return 0
    command = [str(x) for x in (args.command or [])]
    if command and command[0] == "--":
        command = command[1:]
    if args.drill:
        if batch in DRILL_FILES:
            card, relfile = DRILL_FILES[batch]
            entries = [(card, relfile)]
        elif batch in ("A", "B"):
            entries = [DRILL_FILES[k] for k in ("1", "2A", "2B", "3", "4")]
        else:
            print(f"没有扩展示例，等 P15-X27")
            return 0
        if not pathlib.Path("tests/consumer/Cargo.toml").exists():
            card = entries[0][0]
            print(f"没有 tests/consumer/Cargo.toml，等 {card}")
            return 0
        tests = []
        for card, relfile in entries:
            if not pathlib.Path(relfile).exists():
                print(f"没有 {relfile}，等 {card}")
                return 0
            tests.append(pathlib.Path(relfile).stem)
        command = ["cargo", "nextest", "run", "--manifest-path", "tests/consumer/Cargo.toml"]
        for test in tests:
            command += ["--test", test]
    if args.last_segment:
        target = commit or "HEAD"
        last_end, err = _last_nightly_segment(".", target)
        if not last_end:
            print("no earlier segment")
            empty = subprocess.run(["git", "hash-object", "-t", "tree", "/dev/null"], capture_output=True, text=True)
            base = empty.stdout.strip() if empty.returncode == 0 else ""
            if not base:
                print("no earlier segment: cannot read empty tree", file=sys.stderr)
                return 1
            diff = subprocess.run(["git", "diff", "--no-color", "--unified=0", base, target], capture_output=True)
        else:
            ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", last_end, target], capture_output=True, text=True)
            if ancestor.returncode != 0:
                print(f"nightly last segment end {last_end[:7]} is not an ancestor of candidate {target[:7]}", file=sys.stderr)
                return 1
            diff = subprocess.run(["git", "diff", "--no-color", "--unified=0", f"{last_end}...{target}"], capture_output=True)
        if diff.returncode != 0:
            print("cannot diff from nightly last segment", file=sys.stderr)
            return 1
        stage_dir.mkdir(parents=True, exist_ok=True)
        (stage_dir / "step6.diff").write_bytes(diff.stdout)
        if not args.command:
            return 0
    if args.not_run:
        _record_not_run(stage_dir, args, commit, run_id)
        return 0
    name = args.name or f"step{args.step}"
    notes = _record_notes(args)
    if not command:
        print("record needs a command", file=sys.stderr)
        return 2
    timeout_seconds = _parse_duration_seconds(args.timeout)
    token_map = {"dir": str(stage_dir).replace("\\", "/"), "batch": batch}
    if args.repeat and args.repeat > 1:
        for i in range(1, args.repeat + 1):
            tm = dict(token_map)
            tm["i"] = i
            tm["shard"] = i
            _run_recorded(command, stage_dir, f"{name}-{i}", args.step, commit, run_id, timeout_seconds, notes, tm, args.split)
        return 0
    tm = dict(token_map)
    tm["i"] = 1
    tm["shard"] = 1
    _run_recorded(command, stage_dir, name, args.step, commit, run_id, timeout_seconds, notes, tm, args.split)
    return 0
def artifact_id_command(args):
    stage_dir = pathlib.Path(args.dir) if args.dir else pathlib.Path("target") / "gate" / args.stage
    if not stage_dir.is_dir():
        return 0
    repo = args.repo or _repo_name(".")
    if not repo:
        print("artifact-id: GH_REPO is not set", file=sys.stderr)
        return 1
    target_name = f"gate-{args.stage}"
    aid = None
    for page in range(1, 21):
        proc = subprocess.run( ["gh", "api", f"repos/{repo}/actions/runs/{args.run}/artifacts?per_page=100&page={page}"], capture_output=True, text=True)
        if proc.returncode != 0:
            print(proc.stderr, file=sys.stderr)
            return 1
        try:
            doc = json.loads(proc.stdout)
        except ValueError as exc:
            print(f"artifact-id: bad JSON: {exc}", file=sys.stderr)
            return 1
        for art in doc.get("artifacts", []) if isinstance(doc, dict) else []:
            if isinstance(art, dict) and art.get("name") == target_name:
                aid = art.get("id")
                break
        if aid is not None or not isinstance(doc, dict) or len(doc.get("artifacts", [])) < 100:
            break
    if aid is None:
        print(f"artifact {target_name} not found after upload", file=sys.stderr)
        return 1
    mapping = {}
    for path in sorted(stage_dir.rglob("*")):
        if path.is_file() and path.name != "artifacts.json":
            mapping[str(path.relative_to(stage_dir)).replace("\\", "/")] = aid
    (stage_dir / "artifacts.json").write_text( json.dumps(mapping, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0
def due_python_command(args):
    root = pathlib.Path(args.root)
    info = _scene_due_cases(root, args.stage)
    if info is None:
        return 0
    files = []
    for sid, fn in info["due"].get("linux", []):
        cm = (info.get("cases") or {}).get((sid, fn), {})
        if not cm.get("python"):
            continue
        where = str(cm.get("where") or "")
        candidates = [t for t in (cm.get("tests") or []) if str(t).endswith(".py")]
        if where.startswith("test:") and where[5:].endswith(".py"):
            candidates.append(where[5:])
        elif where.endswith(".py"):
            candidates.append(where)
        for path in candidates:
            if path not in files:
                files.append(path)
    for path in sorted(files):
        print(path)
    return 0
def session_record_command(source, out):
    src = pathlib.Path(source)
    try:
        raw = src.read_bytes()
    except OSError as exc:
        print(f"session-record: cannot read {source}: {exc}", file=sys.stderr)
        return 1
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        print("session-record: not utf-8", file=sys.stderr)
        return 1
    sid = ""
    models = {}
    stamps = []
    commit_hits = []
    cards = set()
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        ts = obj.get("timestamp")
        if isinstance(ts, str) and ts:
            stamps.append(ts)
        if obj.get("type") == "session" and obj.get("id") and not sid:
            sid = str(obj["id"])
        msg = obj.get("message") if isinstance(obj.get("message"), dict) else {}
        if msg.get("role") == "assistant":
            model = msg.get("model") or msg.get("modelId") or msg.get("provider") or "unknown"
            models[str(model)] = models.get(str(model), 0) + 1
        for m in re.finditer(r"(?i)\bcommit\b[^0-9a-f]{0,24}([0-9a-f]{40})\b", line):
            commit_hits.append(m.group(1).lower())
        if not commit_hits:
            for m in re.finditer(r"(?<![0-9a-f])([0-9a-f]{40})(?![0-9a-f])", line):
                if m.group(1) != "0" * 40:
                    commit_hits.append(m.group(1))
        for m in re.finditer(r"\bP\d+-[A-Z]\d+\b", line):
            cards.add(m.group(0))
    if not sid:
        print("session-record: no session id", file=sys.stderr)
        return 1
    doc = {"session": sid, "models": models, "start": stamps[0] if stamps else "", "end": stamps[-1] if stamps else "",
           "cards": sorted(cards), "commit": commit_hits[-1] if commit_hits else "",
           "sha256": hashlib.sha256(raw).hexdigest()}
    dest = pathlib.Path(out)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0
def cheap_steps_errors(root, stage):
    root = pathlib.Path(root)
    stage_dir = root / "target" / "gate" / stage
    if not stage_dir.is_dir():
        return ["step 1: no result"]
    candidate = ""
    for mpath in sorted(stage_dir.glob("step1-*.meta.json")):
        meta = _meta_load(mpath)
        if isinstance(meta, dict) and _commit_of(meta):
            candidate = _commit_of(meta)
            break
    if not candidate:
        for name in ("linux.json", "macos.json", "windows.json"):
            if (stage_dir / name).is_file():
                doc, _ = _load_result(stage_dir / name)
                if isinstance(doc, dict) and _commit_of(doc):
                    candidate = _commit_of(doc)
                    break
    docs, errors, _nd, _ts = _raw_stage_evidence(root, stage_dir, stage, candidate)
    out = []
    for step, msg in errors:
        if re.search(r": gate:(?:[6-9]|\d{2,}) is not pass$", msg):
            continue
        if step <= 5 and msg not in out:
            out.append(msg if msg.startswith("step ") else f"step {step}: {msg}")
    required = [("linux.json", 1, "linux"), ("macos.json", 1, "macos"), ("windows.json", 1, "windows"), ("drill.json", 2, "drill"),
                ("usability.json", 3, "usability"), ("audit.json", 4, "audit"),
                ("coverage.json", 5, "coverage")]
    if _due(stage, "2A"):
        required.append(("daily.json", 3, "daily"))
    for name, step, label in required:
        sdoc = None
        path = stage_dir / name
        if path.is_file():
            sdoc, _ = _load_result(path)
        if name in docs:
            doc = docs[name][0]
        elif isinstance(sdoc, dict):
            doc = sdoc
        else:
            msg = f"step {step}: {label}: no result"
            if msg not in out:
                out.append(msg)
            continue
        if not isinstance(doc, dict) or not _is_pass(doc.get("result")):
            msg = f"step {step}: {label}: {doc.get('message') if isinstance(doc, dict) else '' or 'no result'}".strip()
            if msg not in out:
                out.append(msg)
        if isinstance(sdoc, dict):
            if _is_pass(sdoc.get("result")) and not _is_pass(doc.get("result")):
                msg = f"step {step}: {label}: summary JSON says pass but raw output failed"
                if msg not in out:
                    out.append(msg)
            if candidate and _commit_of(sdoc) and _commit_of(sdoc) != candidate:
                msg = f"step {step}: {label}: result is for another commit"
                if msg not in out:
                    out.append(msg)
    return out
def _print_errors(errors):
    for e in errors:
        print(e)
def selftest_command(argv):
    selectors = list(argv) or list(GATE_SELFTEST_CLASSES)
    root = pathlib.Path(__file__).resolve().parent.parent
    tests = root / "tools" / "tests" / "test_checks.py"
    if not tests.is_file():
        print(f"selftest: no {tests}", file=sys.stderr)
        return 1
    return subprocess.run([sys.executable, "-I", str(tests), *selectors], cwd=root).returncode

def outer_eval_lines(root, merged=None):
    return runpy.run_path(str(pathlib.Path(__file__).with_name("outer.py")))["eval_lines"](root, merged)
def _stage_command(raw):
    sp = argparse.ArgumentParser(description="批门九步核验")
    if raw[0] == "stage":
        sp.add_argument("stage", choices=STAGES_ORDER)
        args_in = raw[1:]
    else:
        sp.add_argument("--stage", required=True, choices=STAGES_ORDER)
        args_in = raw
    sp.add_argument("--root", default=".")
    sa = sp.parse_args(args_in)
    stage = getattr(sa, "stage", None)
    errors, report = stage_report(sa.root, stage)
    _print_errors(errors)
    return 1 if errors else 0

def _build_parser():
    parser = argparse.ArgumentParser(description="CI 结果核验与切换对照")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("jobs")
    p.add_argument("--ref", default=os.environ.get("GITHUB_REF"))
    p.add_argument("--root", default=".")
    p.add_argument("--ci", required=True)
    p.add_argument("--event", required=True)
    p.add_argument("--os", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--results", required=True)
    p.add_argument("--expected")
    p.add_argument("--pure-test", action="store_true")
    p = sub.add_parser("routes")
    p.add_argument("--ref", default=os.environ.get("GITHUB_REF"))
    p.add_argument("--ci", required=True)
    p.add_argument("--event", required=True)
    p.add_argument("--os", required=True)
    p.add_argument("--vars", required=True)
    p = sub.add_parser("compare")
    p.add_argument("--reference", required=True)
    p.add_argument("--candidate", required=True)
    p = sub.add_parser("parity")
    p.add_argument("--hosted", required=True)
    p.add_argument("--private", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--control", required=True)
    p = sub.add_parser("unchanged")
    p.add_argument("--ci", required=True)
    p.add_argument("--digest", required=True)
    p = sub.add_parser("main-proof")
    p.add_argument("--runs", required=True)
    p.add_argument("--commit", required=True)
    p = sub.add_parser("provenance")
    p.add_argument("--nightly", required=True)
    p.add_argument("--release", required=True)
    p = sub.add_parser("digest")
    p.add_argument("commit")
    p.add_argument("--root", default=".")
    p = sub.add_parser("release-check")
    p.add_argument("--tag", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--root", default=".")
    p.add_argument("--repo")
    p = sub.add_parser("fetch-candidate")
    p.add_argument("--tag", required=True)
    p.add_argument("--commit", default="")
    p.add_argument("--root", default=".")
    p.add_argument("--repo")
    p = sub.add_parser("record")
    p.add_argument("--step", type=int, required=True)
    p.add_argument("--name", default="")
    p.add_argument("--dir", dest="stage_dir", default="")
    p.add_argument("--need", action="append", default=[])
    p.add_argument("--due-from", default="")
    p.add_argument("--not-run", action="store_true")
    p.add_argument("--authorized", choices=["true", "false"], default=None)
    p.add_argument("--disclosed", choices=["true", "false"], default=None)
    p.add_argument("--note", action="append", default=[])
    p.add_argument("--repeat", type=int, default=0)
    p.add_argument("--timeout", default="")
    p.add_argument("--last-segment", action="store_true")
    p.add_argument("--split", action="store_true")
    p.add_argument("--drill", action="store_true")
    p.add_argument("command", nargs=argparse.REMAINDER)
    p = sub.add_parser("artifact-id")
    p.add_argument("--stage", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--dir", default="")
    p.add_argument("--repo")
    p = sub.add_parser("session-record")
    p.add_argument("source")
    p.add_argument("--out", required=True)
    p = sub.add_parser("due-python")
    p.add_argument("--stage", required=True, choices=STAGES_ORDER)
    p.add_argument("--root", default=".")
    p = sub.add_parser("cheap-steps")
    p.add_argument("--stage", required=True, choices=STAGES_ORDER)
    p.add_argument("--root", default=".")
    return parser

def _dispatch_command(a):
    if a.cmd == "record":
        return record_command(a)
    if a.cmd == "artifact-id":
        return artifact_id_command(a)
    if a.cmd == "session-record":
        return session_record_command(a.source, a.out)
    if a.cmd == "due-python":
        return due_python_command(a)
    if a.cmd == "cheap-steps":
        errs = cheap_steps_errors(a.root, a.stage)
        _print_errors(errs)
        return 1 if errs else 0
    if a.cmd == "jobs":
        ci = pathlib.Path(a.ci).read_text(encoding="utf-8")
        results = json.loads(pathlib.Path(a.results).read_text(encoding="utf-8"))
        expected = json.loads(pathlib.Path(a.expected).read_text(encoding="utf-8")) if a.expected else None
        errors = check_jobs_run(ci, a.event, a.os == "true", a.sha, results, expected, a.pure_test, getattr(a, "ref", None))
        try:
            ev = outer_eval_lines(pathlib.Path(getattr(a, "root", ".")), None)
            if ev:
                print("\n".join(ev))
        except Exception as exc:
            errors.append(f"outer eval lines: {exc}")
    elif a.cmd == "routes":
        ci = pathlib.Path(a.ci).read_text(encoding="utf-8")
        variables = json.loads(pathlib.Path(a.vars).read_text(encoding="utf-8"))
        print(json.dumps(route_table(ci, a.event, a.os == "true", variables, ref=getattr(a, "ref", None)), ensure_ascii=False, indent=2))
        return 0
    elif a.cmd == "compare":
        ref = json.loads(pathlib.Path(a.reference).read_text(encoding="utf-8"))
        cand = json.loads(pathlib.Path(a.candidate).read_text(encoding="utf-8"))
        errors = compare_hosted(ref, cand)
    elif a.cmd == "parity":
        errors = ["还没接上真实记录，不许切机"]
    elif a.cmd == "unchanged":
        ci = pathlib.Path(a.ci).read_text(encoding="utf-8")
        errors = unchanged_errors(ci, a.digest)
    elif a.cmd == "main-proof":
        runs = json.loads(pathlib.Path(a.runs).read_text(encoding="utf-8"))
        errors = main_proof_errors(runs, a.commit)
    elif a.cmd == "digest":
        lines = digest_lines(a.root, a.commit)
        if lines is None:
            print(f"cannot read commit {a.commit}")
            return 1
        for line in lines:
            print(line)
        return 0
    elif a.cmd == "release-check":
        if a.repo:
            set_repo_override(a.repo)
        errors = release_errors(a.root, a.tag, a.commit, a.repo)
    elif a.cmd == "fetch-candidate":
        if a.repo:
            set_repo_override(a.repo)
        parsed = _parse_tag(a.tag)
        errors = []
        if parsed is None:
            errors.append(f"bad tag {a.tag}")
        else:
            stage = gate_stage_for_tag(a.tag)
            if stage is not None:
                cand, _ = _gate_candidate(a.root, stage)
                if cand:
                    ok_fetch, fetch_reason = _ensure_commit(a.root, a.repo or _repo_name(a.root), cand)
                    if not ok_fetch:
                        errors.append(f"cannot fetch candidate {cand}: {fetch_reason}")
        _print_errors(errors)
        return 1 if errors else 0
    else:
        nightly = pathlib.Path(a.nightly).read_text(encoding="utf-8")
        release = pathlib.Path(a.release).read_text(encoding="utf-8")
        errors = provenance_errors(nightly, release)
    _print_errors(errors)
    return 1 if errors else 0

def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw and raw[0] in ("nightly", "audit-merge"):
        ga = _audit_mod()
        return ga.cli_command(raw[0], raw[1:]) if ga else 2
    if raw and raw[0] == "--selftest":
        return selftest_command(raw[1:])
    if raw and (raw[0] == "--stage" or raw[0] == "stage"):
        return _stage_command(raw)
    a = _build_parser().parse_args(argv)
    return _dispatch_command(a)

from gate_ci import BIG, B_ONLY_SCENES, EXCLUDED_FILES, EXCLUDED_PREFIXES, GATE_SELFTEST_CLASSES, GATE_STAGE_BY_VERSION, JOBS_PARITY, J_DUE_COUNTS, PACKAGES, PROGRESSIVE_ROWS, REAL_EVIDENCE_FILES, RESULT_LABELS, SKIP_PARITY, SMALL, STAGES_ORDER, STAGE_FILES, STAGE_RANK, UX_BY_STAGE, _AUDIT_MOD, _audit_mod, _display_name, _eval_runner, _github_expressions, _has_secret_usage, _if_value, _job_blocks, _job_matrix_oses, _job_parts, _live_guard, _main_guarded, _nightly_jobs, _parity_inspect, _parse_tag, _parse_yaml_list, _run_contains, _secret_names, _steps, _strip_yaml_comments, _toml, assign_slots, check_jobs_run, ci_jobs, compare_exports, compare_hosted, feature_tree, main_proof_errors, nextest_fail_fast_errors, normalize_ci, provenance_errors, requeue_after_removal, route_table, run_nextest, secrets_reachable, testkit_errors, unchanged_errors, watch_offline
from gate_plan import JUDGE_V1_SAMPLE, _BOOTSTRAP_CACHE, _REPO_OVERRIDE, _artifact_id, _bootstrap_module, _ca_manifest, _commit_of, _due, _due_scenes, _field_valid, _fn_matches, _gh, _gh_api, _gh_api_result, _gh_bytes, _is_pass, _issue_lookup, _items_of, _jobs_due, _judge_due, _load_artifacts_mapping, _load_result, _meta_common, _meta_json_text, _meta_load, _meta_raw_text, _model_recorded, _normalize_model, _parse_review, _parse_slowdown, _prog_matches, _progressive_due, _read_acceptance, _repo_name, _review_file_errors, _section_value, _sections_ok, _session_record_for, _stage_index, _stage_review_cards, _step_for_name, _task_cards, _validate_jobs, _validate_jobs_rows, _validate_judge, gate_stage_for_tag, job_manifest, progressive_manifest, report_step_errors, set_repo_override
from gate_steps1 import _ca_marker_states, _entries_state, _ev_step1, _ev_step2, _ev_step3, _ev_step4, _ev_step5, _ev_step6, _ev_step7, _parse_test_log, _parse_test_log_entries, _progressive_raw_states, _raw_stage_evidence, _raw_text_status, _scene_due_cases
from gate_steps2 import _disclosed_suites, _ev_pending_gate, _ev_step9, _mutant_critical, _mutant_verdict_errors, _no_mutants_messages, _not_run_disclosure, _parse_finish_runs, _raw_row_passed, _verdicts_doc, _verdicts_entries, _verdicts_map, fin_run_pass
from gate_result import DRILL_FILES, _accepted_status, _branch_contains, _ensure_commit, _expected_gate_app, _gate_candidate, _git, _git_text, _has_commit, _real_clock_ok, _stage_report_tail, _stage_result_errors, digest_lines, gate_passed_errors, packaged_paths, release_errors, stage_report, tree_digest
