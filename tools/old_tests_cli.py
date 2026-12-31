"""CLI and split run/judge report for tools/old_tests.py (#512)."""
import json
import os
import pathlib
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


def _run_report(opts):
    root = opts["root"]
    base, head = opts["base"], opts["head"]
    errors = []
    try:
        files = ot.changed_old_test_files(root, base, head)
    except RuntimeError as exc:
        files = []
        errors.append(str(exc))
    replaces, allows = _replaces_allows(root, opts["card_id"])
    for path in files:
        base_text = ot._git_text(root, base, path)
        head_text = ot._git_text(root, head, path)
        if base_text is None:
            errors.append(f"{path}: old test file missing on base")
            continue
        if head_text is None:
            errors.append(f"{path}: old test file deleted or renamed")
            continue
        started = time.monotonic()
        errs = ot.check_change(base_text, head_text, path, timeout=opts["timeout"], root=root,
                               checkout_ref=head, plan_log=opts["plan_log"],
                               allowed_tests=replaces.get(path, set()))
        elapsed = time.monotonic() - started
        print(f"FILE {path} elapsed={elapsed:.3f}s result={'FAIL' if errs else 'PASS'}")
        errors.extend(f"{path}: {err}" for err in errs)
    out = pathlib.Path(opts["report"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"changed": files, "errors": errors, "allows": allows},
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
    if valid_tc:
        for path in report.get("changed", []):
            base_text = ot._git_text(opts["root"], opts["base"], path) or ""
            names = ot.recognize_old_tests(path, base_text) or ["__main__"]
            print(f"ALLOW test-change-ok: {path}: {', '.join(names)}")
        print("old_tests: 0 problem(s)")
        return 0
    for line in report.get("allows", []):
        print(line)
    errors = list(report.get("errors", []))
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
    for path in files:
        base_text = ot._git_text(root, base, path)
        head_text = ot._git_text(root, head, path)
        if base_text is None:
            errors.append(f"{path}: old test file missing on base")
            continue
        if head_text is None:
            errors.append(f"{path}: old test file deleted or renamed")
            continue
        started = time.monotonic()
        errs = ot.check_change(base_text, head_text, path, timeout=opts["timeout"], root=root,
                               checkout_ref=head, plan_log=opts["plan_log"],
                               allowed_tests=replaces.get(path, set()))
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
