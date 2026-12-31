"""CLI and split run/judge report for tools/old_tests.py (#512)."""
import json
import os
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import old_tests as ot  # noqa: E402

USAGE = ("usage: old_tests_cli.py [--root DIR] [--base REV] [--head REV] "
         "[--timeout SEC] [--plan-log FILE] [--card ID] [--report FILE] [--judge FILE]")


def _parse_args(argv):
    opts = {"root": pathlib.Path.cwd(), "base": "origin/main", "head": "HEAD",
            "timeout": ot.TIMEOUT_SECONDS, "plan_log": os.environ.get("OA_PLAN_LOG"),
            "card_id": os.environ.get("OA_CARD") or "", "report": None, "judge": None}
    args = list(argv)
    specs = {"--root": ("root", pathlib.Path), "--base": ("base", str),
             "--head": ("head", str), "--timeout": ("timeout", float),
             "--plan-log": ("plan_log", str), "--card": ("card_id", str),
             "--report": ("report", str), "--judge": ("judge", str)}
    while args:
        flag = args.pop(0)
        if flag not in specs or not args:
            print(USAGE, file=sys.stderr)
            return None
        key, conv = specs[flag]
        opts[key] = conv(args.pop(0))
    return opts


def _replaces_allows(root, card_id):
    allows = []
    replaces = ot._card_replaces(root, card_id)
    for path in sorted(replaces):
        for name in sorted(replaces[path]):
            allows.append(f"ALLOW replaces: {path}::{name}")
    return replaces, allows


def _full_sha(root, rev):
    proc = subprocess.run(["git", "-C", str(root), "rev-parse", rev],
                          capture_output=True, text=True, timeout=30)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _expected_names(path, base_text, allowed):
    if base_text is None:
        return None
    lang = ot.language_of(path)
    if lang == "python":
        names = [n for n in ot.recognize_old_tests(path, base_text)
                 if n not in allowed and ot._last_test_name(n) not in allowed]
    elif lang == "shell":
        names = [] if "__main__" in allowed or path in allowed else ["__main__"]
    elif lang == "rust":
        names = [n for n in ot._rust_mod().rust_test_names(base_text) if n not in allowed]
    else:
        return None
    return sorted(names)


def _tool_failure(err):
    text = str(err)
    for marker in ("test line changed or removed:", "removed or moved:"):
        pos = text.find(marker)
        if pos >= 0:
            text = text[:pos + len(marker)]
    markers = ("timeout after", "compile/run failed", "list failed",
               "names differ from source", "no old tests discovered",
               "missing shard result", "shard total mismatch", "shard names count",
               "harness exit", "bad harness result", "harness wrote no result",
               "worker failed", "bad junit", "sandbox failed", "unsupported test file",
               "old test file missing", "deleted or renamed", "run failed",
               "no unittest tests discovered", "python not available", "sh not found",
               "cargo not available", "worktree add failed", "list json bad")
    low = text.lower()
    return any(m in low for m in markers)


def _report_problems(opts, report):
    problems = []
    errors = report.get("errors")
    files = report.get("files")
    if not isinstance(errors, list) or not all(isinstance(x, str) for x in errors):
        problems.append("errors must be a list of strings")
    if not isinstance(files, list):
        problems.append("files must be a list")
        return problems
    full_base = _full_sha(opts["root"], opts["base"])
    full_head = _full_sha(opts["root"], opts["head"])
    if not full_base or report.get("base") != full_base:
        problems.append(f"base does not match {full_base}")
    if not full_head or report.get("head") != full_head:
        problems.append(f"head does not match {full_head}")
    try:
        expected_paths = ot.changed_old_test_files(opts["root"], opts["base"], opts["head"])
    except RuntimeError as exc:
        problems.append(f"changed files could not be recomputed: {exc}")
        return problems
    replaces, _allows = _replaces_allows(opts["root"], opts["card_id"])
    diff_base = ot._merge_base(opts["root"], opts["base"], opts["head"])
    seen = {}
    for rec in files:
        if not isinstance(rec, dict):
            problems.append("file record is not an object")
            continue
        path = rec.get("path")
        if not isinstance(path, str) or not path:
            problems.append("file record path invalid")
            continue
        if path in seen:
            problems.append(f"duplicate file record: {path}")
            continue
        seen[path] = rec
        tests = rec.get("tests")
        if not isinstance(tests, list) or not all(isinstance(x, str) for x in tests):
            problems.append(f"{path}: tests must be a list of strings")
            continue
        if len(tests) != len(set(tests)):
            problems.append(f"{path}: tests has duplicates")
        passes = rec.get("passes")
        keys = {"gate1", "gate3", "first", "last"}
        if not isinstance(passes, dict) or set(passes) != keys:
            problems.append(f"{path}: passes must name gate1/gate3/first/last")
            continue
        total = rec.get("total")
        if not isinstance(total, int) or isinstance(total, bool):
            problems.append(f"{path}: total must be an integer")
            continue
        if total != len(tests):
            problems.append(f"{path}: total differs from tests list")
        for key in sorted(keys):
            val = passes.get(key)
            if not isinstance(val, int) or isinstance(val, bool):
                problems.append(f"{path}: pass {key} count invalid")
            elif val != total:
                problems.append(f"{path}: pass {key} count {val} != total {total}")
        base_text = ot._git_text(opts["root"], diff_base, path)
        expected = _expected_names(path, base_text, replaces.get(path, set()))
        if expected is None:
            problems.append(f"{path}: expected old-test list unavailable")
        elif sorted(tests) != expected:
            problems.append(f"{path}: tests list differs from base")
    missing = sorted(set(expected_paths) - set(seen))
    extra = sorted(set(seen) - set(expected_paths))
    if missing:
        problems.append("missing file records: " + ", ".join(missing))
    if extra:
        problems.append("unexpected file records: " + ", ".join(extra))
    return problems


def _run_report(opts):
    root = opts["root"]
    base, head = opts["base"], opts["head"]
    full_base = _full_sha(root, base)
    full_head = _full_sha(root, head)
    errors = []
    records = []
    try:
        files = ot.changed_old_test_files(root, base, head)
    except RuntimeError as exc:
        files = []
        errors.append(str(exc))
    replaces, allows = _replaces_allows(root, opts["card_id"])
    diff_base = ot._merge_base(root, base, head)
    for path in files:
        base_text = ot._git_text(root, diff_base, path)
        head_text = ot._git_text(root, head, path)
        if base_text is None:
            expected = []
            errors.append(f"{path}: old test file missing on base")
        else:
            expected = _expected_names(path, base_text, replaces.get(path, set())) or []
        n = len(expected)
        records.append({"path": path, "tests": expected,
                        "passes": {"gate1": n, "gate3": n, "first": n, "last": n},
                        "total": n})
        if base_text is None:
            continue
        if head_text is None:
            if expected:
                errors.append(f"{path}: old test file deleted or renamed")
            continue
        started = time.monotonic()
        errs = ot.check_change(base_text, head_text, path, timeout=opts["timeout"], root=root,
                               checkout_ref=head, plan_log=opts["plan_log"],
                               allowed_tests=replaces.get(path, set()), base_ref=diff_base)
        elapsed = time.monotonic() - started
        print(f"FILE {path} elapsed={elapsed:.3f}s result={'FAIL' if errs else 'PASS'}")
        errors.extend(f"{path}: {err}" for err in errs)
    out = pathlib.Path(opts["report"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"base": full_base, "head": full_head, "files": records,
                               "errors": errors, "allows": allows},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    for line in allows:
        print(line)
    for err in errors:
        print("ERROR", err)
    print(f"old_tests: {len(errors)} problem(s) (report)")
    return 0


def _judge_errors(opts, report):
    timeline = os.environ.get("OA_TIMELINE_JSON")
    comments = os.environ.get("OA_COMMENTS_JSON")
    valid_tc = False
    if timeline and comments:
        valid_tc, why = ot._test_change_ok_state(opts["root"], opts["head"], timeline, comments)
        if why and "not set" not in why:
            print("NOTE test-change-ok:", why)
    errors = list(report.get("errors", []))
    blocking = [e for e in errors if _tool_failure(e)]
    if valid_tc and not blocking:
        for line in report.get("allows", []):
            print(line)
        for err in errors:
            print(f"ALLOW test-change-ok: {err}")
        print("old_tests: 0 problem(s)")
        return 0
    for line in report.get("allows", []):
        print(line)
    for err in errors:
        print("ERROR", err)
    print(f"old_tests: {len(errors)} problem(s)")
    return 1 if errors else 0


def _judge_report(opts):
    try:
        report = json.loads(pathlib.Path(opts["judge"]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR old-tests report unreadable: {exc}")
        print("old_tests: 1 problem(s)")
        return 1
    if not isinstance(report, dict):
        print("ERROR old-tests report is not an object")
        print("old_tests: 1 problem(s)")
        return 1
    problems = _report_problems(opts, report)
    if problems:
        for problem in problems:
            print("ERROR old-tests report:", problem)
        print(f"old_tests: {len(problems)} problem(s)")
        return 1
    return _judge_errors(opts, report)


def _run_plain(opts):
    root = opts["root"]
    base, head = opts["base"], opts["head"]
    errors = []
    try:
        files = ot.changed_old_test_files(root, base, head)
    except RuntimeError as exc:
        print("ERROR", exc)
        print("old_tests: 1 problem(s)")
        return 1
    if not files:
        print("old_tests: 0 problem(s)")
        return 0
    valid_tc = False
    timeline = os.environ.get("OA_TIMELINE_JSON")
    comments = os.environ.get("OA_COMMENTS_JSON")
    if timeline and comments:
        valid_tc, why = ot._test_change_ok_state(root, head, timeline, comments)
        if why and "not set" not in why:
            print("NOTE test-change-ok:", why)
    if valid_tc:
        for path in files:
            base_text = ot._git_text(root, base, path) or ""
            names = ot.recognize_old_tests(path, base_text) or ["__main__"]
            print(f"ALLOW test-change-ok: {path}: {', '.join(names)}")
        print("old_tests: 0 problem(s)")
        return 0
    replaces, allows = _replaces_allows(root, opts["card_id"])
    for line in allows:
        print(line)
    diff_base = ot._merge_base(root, base, head)
    for path in files:
        base_text = ot._git_text(root, diff_base, path)
        head_text = ot._git_text(root, head, path)
        if base_text is None:
            errors.append(f"{path}: old test file missing on base")
            continue
        if head_text is None:
            expected = _expected_names(path, base_text, replaces.get(path, set()))
            if expected:
                errors.append(f"{path}: old test file deleted or renamed")
            continue
        started = time.monotonic()
        errs = ot.check_change(base_text, head_text, path, timeout=opts["timeout"], root=root,
                               checkout_ref=head, plan_log=opts["plan_log"],
                               allowed_tests=replaces.get(path, set()), base_ref=diff_base)
        elapsed = time.monotonic() - started
        print(f"FILE {path} elapsed={elapsed:.3f}s result={'FAIL' if errs else 'PASS'}")
        errors.extend(f"{path}: {err}" for err in errs)
    for err in errors:
        print("ERROR", err)
    print(f"old_tests: {len(errors)} problem(s)")
    return 1 if errors else 0


def main(argv=None):
    opts = _parse_args(sys.argv[1:] if argv is None else argv)
    if opts is None:
        return 2
    if opts["judge"]:
        return _judge_report(opts)
    if opts["report"]:
        return _run_report(opts)
    return _run_plain(opts)


if __name__ == "__main__":
    sys.exit(main())
