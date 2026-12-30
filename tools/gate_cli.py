import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import runpy
import subprocess
import sys
import threading
from gate_ci import (STAGES_ORDER, check_jobs_run, compare_hosted, main_proof_errors,
    provenance_errors, route_table, unchanged_errors
)
from gate_plan import (_commit_of, _due, _gh_api_result, _is_pass, _load_result, _not_run_disclosure, _scene_due_cases
)
from gate_release import (digest_lines
)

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
def _print_errors(errors):
    for e in errors:
        print(e)

def outer_eval_lines(root, merged=None):
    return runpy.run_path(str(pathlib.Path(__file__).with_name("outer.py")))["eval_lines"](root, merged)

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

def _record_last_segment(stage_dir, args, commit, last_segment_fn):
    target = commit or "HEAD"
    last_end, err = last_segment_fn(".", target)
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
    return None

def _last_nightly_file(root):
    for rel in ("target/nightly/segments.jsonl", "target/nightly/last-segment.json"):
        path = root / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            return True, None
        rows = []
        if path.suffix == ".json":
            try:
                doc = json.loads(text)
            except ValueError as exc:
                return True, None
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
        return True, end or None
    return False, None

def _dispatch_other(a):
    if a.cmd == "session-record":
        return session_record_command(a.source, a.out)
    if a.cmd == "due-python":
        return due_python_command(a)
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
    else:
        nightly = pathlib.Path(a.nightly).read_text(encoding="utf-8")
        release = pathlib.Path(a.release).read_text(encoding="utf-8")
        errors = provenance_errors(nightly, release)
    _print_errors(errors)
    return 1 if errors else 0

def _cheap_steps_report(root, stage, stage_dir, candidate, docs, errors):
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
    found, end = _last_nightly_file(root)
    if found:
        return (end, "") if end else (None, "no earlier segment")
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
