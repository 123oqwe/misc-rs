"""Rust old-test true-run support for tools/old_tests.py (#503/#413)."""
import contextlib
import importlib.util
import json
import os
import pathlib
import re
import signal
import subprocess
import tempfile
import time
import tomllib
import xml.etree.ElementTree as ET

CANARY = 'assert_eq!(1, 2, "canary");'


def _load_src():
    path = pathlib.Path(__file__).with_name("old_tests_rust_src.py")
    spec = importlib.util.spec_from_file_location("old_tests_rust_src", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_io():
    path = pathlib.Path(__file__).with_name("old_tests_io.py")
    spec = importlib.util.spec_from_file_location("old_tests_io", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_SRC = _load_src()
_IO = _load_io()
_MOD_RE = _SRC._MOD_RE
_mod_matches = _SRC._mod_matches
_declared_module_prefix = _SRC._declared_module_prefix
_rust_module_prefix = _SRC._rust_module_prefix
_rust_test_attrs = _SRC._rust_test_attrs
rust_test_names = _SRC.rust_test_names
_match_brace = _SRC._match_brace
_split_attr_args = _SRC._split_attr_args
_test_attr = _SRC._test_attr
_should_panic_sig = _SRC._should_panic_sig
_macro_generated_functions = _SRC._macro_generated_functions
rust_functions = _SRC.rust_functions
_mask_rust = _SRC._mask_rust
_file_zero_depth = _SRC._file_zero_depth
_rust_zero_depth_lines = _SRC._rust_zero_depth_lines
_rust_norm = _SRC._rust_norm
_rust_assertion_lines = _SRC._rust_assertion_lines
_rust_body_lines = _SRC._rust_body_lines
_insert_before_line = _SRC._insert_before_line
_empty_body = _SRC._empty_body


def rust_package_target(root, path):
    root = pathlib.Path(root)
    parts = pathlib.Path(path).parts
    manifest_dir = None
    pkg = ""
    data = {}
    for i in range(len(parts) - 1, -1, -1):
        base = root if i == 0 else root.joinpath(*parts[:i])
        cfg = base / "Cargo.toml"
        if not cfg.is_file():
            continue
        try:
            cur = tomllib.loads(cfg.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        package = cur.get("package") if isinstance(cur, dict) else None
        name = package.get("name") if isinstance(package, dict) else None
        if isinstance(name, str) and name.strip():
            manifest_dir, pkg, data = base, name.strip(), cur
            break
    if manifest_dir is None:
        raise ValueError(f"Rust test path has no package Cargo.toml: {path}")
    rel = pathlib.Path(path).relative_to(manifest_dir.relative_to(root))
    rparts = rel.parts
    if "tests" not in rparts:
        raise ValueError(f"Rust test path is not under tests/: {path}")
    ti = rparts.index("tests")
    if ti + 1 >= len(rparts):
        raise ValueError(f"bad Rust test path: {path}")
    first = rparts[ti + 1]
    if first.endswith(".rs") and len(rparts) == ti + 2:
        return pkg, first[:-3]
    if not first.endswith(".rs") and (manifest_dir / "tests" / first / "main.rs").is_file():
        return pkg, first
    found = _target_containing(manifest_dir, rel, data)
    if found:
        return pkg, found
    target = first[:-3] if first.endswith(".rs") else first
    return pkg, target


def _target_containing(manifest_dir, rel, data):
    roots = {}
    tests_dir = manifest_dir / "tests"
    if tests_dir.is_dir():
        for child in sorted(tests_dir.iterdir()):
            if child.is_file() and child.suffix == ".rs":
                roots[child.stem] = child
            elif child.is_dir() and (child / "main.rs").is_file():
                roots[child.name] = child / "main.rs"
    entries = data.get("test") if isinstance(data, dict) else None
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            name, path = entry.get("name"), entry.get("path")
            if isinstance(name, str) and isinstance(path, str):
                candidate = manifest_dir / path
                if candidate.is_file():
                    roots[name] = candidate
    changed = (manifest_dir / rel).resolve()
    def visit(src, seen):
        src = src.resolve()
        if src == changed:
            return True
        if src in seen or not src.is_file():
            return False
        seen.add(src)
        try:
            text = src.read_text(encoding="utf-8")
        except OSError:
            return False
        for match, masked, no_comments in _mod_matches(text):
            pathtext, name = match.group(1), match.group(2)
            if pathtext:
                cand = src.parent / pathtext
                if visit(cand, seen):
                    return True
                continue
            sub = src.parent if src.name in ("main.rs", "lib.rs", "mod.rs") else src.parent / src.stem
            for cand in (sub / f"{name}.rs", sub / name / "mod.rs"):
                if visit(cand, seen):
                    return True
        return False
    for name, root_file in sorted(roots.items()):
        if visit(root_file, set()):
            return name
    return None


def _has_feature(root, pkg, feature):
    for cfg in pathlib.Path(root).rglob("Cargo.toml"):
        if "target" in cfg.parts:
            continue
        try:
            data = tomllib.loads(cfg.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if ((data.get("package") or {}).get("name")) != pkg:
            continue
        features = data.get("features") or {}
        return isinstance(features, dict) and feature in features
    return False


def _toml_header_parts(line):
    raw = line.strip()
    if not raw.startswith("[") or raw.startswith("[["):
        return None
    quote = None
    end = None
    for i, ch in enumerate(raw[1:], 1):
        if quote:
            if ch == quote and raw[i - 1] != "\\":
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "]":
            end = i
            break
    if end is None:
        return None
    inner = raw[1:end]
    parts, cur, quote = [], [], None
    for ch in inner:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch == ".":
            parts.append("".join(cur).strip().strip("\"'"))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur).strip().strip("\"'"))
    return tuple(parts)


def _toml_section(lines, key):
    for i, line in enumerate(lines):
        if _toml_header_parts(line) == key:
            j = i + 1
            while j < len(lines) and _toml_header_parts(lines[j]) is None:
                j += 1
            return i, j
    return None


def _set_toml_value(lines, section_key, key_name, value):
    bounds = _toml_section(lines, section_key)
    rx = re.compile(r'^\s*(?:"' + re.escape(key_name) + r'"|\'' + re.escape(key_name)
                    + r'\'|' + re.escape(key_name) + r')\s*=')
    if bounds is None:
        lines.extend(["[" + ".".join(section_key) + "]", f"{key_name} = {value}"])
        return
    start, end = bounds
    for i in range(start + 1, end):
        if rx.match(lines[i]):
            lines[i] = f"{key_name} = {value}"
            return
    lines.insert(start + 1, f"{key_name} = {value}")


def _ensure_ci_config(root):
    text = _IO.safe_read(root, ".config/nextest.toml", "")
    lines = text.splitlines()
    _set_toml_value(lines, ("profile", "ci"), "fail-fast", "false")
    _set_toml_value(lines, ("profile", "ci", "junit"), "path", '"junit.xml"')
    _IO.safe_write(root, ".config/nextest.toml", "\n".join(lines) + "\n")


def _run_capture(cmd, cwd, timeout, env=None):
    try:
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, errors="replace", start_new_session=True, env=env)
    except FileNotFoundError:
        return None, "", "", False
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err, False
    except subprocess.TimeoutExpired:
        if hasattr(os, "killpg"):
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:  # 丢：进程组已没了，退回只杀子进程
                proc.kill()
        else:
            proc.kill()
        try:
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:  # 丢：已杀进程组，管道不开也罢
            pass
        return None, "", "", True


def _rust_run(root, path, pkg, target, timeout, selected=None):
    root = pathlib.Path(root)
    _ensure_ci_config(root)
    junit = root / "target" / "nextest" / "ci" / "junit.xml"
    if junit.exists():
        junit.unlink()
    cmd = ["cargo", "nextest", "run", "-p", pkg, "--test", target, "--profile", "ci"]
    if _has_feature(root, pkg, "testkit"):
        cmd += ["--features", "testkit"]
    if selected:
        cmd += [str(name) for name in selected]
    rc, out, err, timed = _run_capture(cmd, root, timeout,
                                       env={**os.environ, "CARGO_TERM_COLOR": "never"})
    if rc is None and not timed and not out and not err:
        return {"error": "cargo not available"}
    if timed:
        return {"error": f"timeout after {timeout}s"}
    cases = {}
    if junit.is_file():
        try:
            tree = ET.parse(junit)
            for tc in tree.iter("testcase"):
                name = tc.get("name", "")
                ok = not any(tc.find(tag) is not None for tag in ("failure", "error", "skipped"))
                cases[name] = ok if name not in cases else cases[name] and ok
        except (OSError, ET.ParseError) as exc:
            return {"error": f"bad junit: {exc}"}
    if rc != 0 and not cases:
        tail = (err or out).strip().splitlines()
        detail = " | ".join(x.strip() for x in tail[-4:])[:400]
        return {"error": "compile/run failed: " + (detail or f"exit {rc}")}
    return {"cases": cases, "rc": rc}


def _case_for(cases, name, path=None, root=None):
    qualified = name
    if path:
        prefix = _rust_module_prefix(path, root)
        if prefix and not name.startswith(prefix + "::"):
            qualified = prefix + "::" + name
    if qualified in cases:
        return cases[qualified]
    if name in cases:
        return cases[name]
    hits = [val for key, val in cases.items()
            if key == qualified or key.endswith("::" + qualified)]
    return hits[0] if len(hits) == 1 else None


def _write_rust_file(run_root, path, text, seq=1):
    time.sleep(1.1)
    _IO.safe_write(run_root, path, text)


def _rust_old_names(base_text, allowed_tests):
    allowed = set(allowed_tests or ())
    return [n for n in rust_test_names(base_text) if n not in allowed]


def _rust_list_names(root, pkg, target, timeout):
    cmd = ["cargo", "nextest", "list", "-p", pkg, "--test", target, "--message-format", "json"]
    if _has_feature(root, pkg, "testkit"):
        cmd += ["--features", "testkit"]
    rc, out, err, timed = _run_capture(cmd, root, timeout,
                                       env={**os.environ, "CARGO_TERM_COLOR": "never"})
    if rc is None and not timed and not out and not err:
        return None, "cargo not available"
    if timed:
        return None, f"timeout after {timeout}s"
    if rc != 0:
        tail = (err or out).strip().splitlines()
        return None, "list failed: " + " | ".join(x.strip() for x in tail[-3:])[:300]
    try:
        data = json.loads(out)
    except ValueError as exc:
        return None, f"list JSON bad: {exc}"
    names = set()
    def walk(obj):
        if isinstance(obj, dict):
            if isinstance(obj.get("testcases"), dict):
                names.update(str(k).split(" ")[0] for k in obj["testcases"])
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)
    walk(data)
    return names, ""


def _rust_target_known(run_root, path, changed_file, changed_text):
    root = pathlib.Path(run_root)
    parts = pathlib.Path(path).parts
    ti = max(i for i, part in enumerate(parts) if part == "tests")
    after = parts[ti + 1:]
    if after[0].endswith(".rs"):
        root_file = root.joinpath(*parts)
        tdir = root_file.parent
    else:
        tdir = root.joinpath(*parts[:ti + 2])
        root_file = tdir / "main.rs"
    known = set()
    visited = set()
    changed = pathlib.Path(changed_file).resolve()

    def read_text(src):
        if src.resolve() == changed:
            return changed_text
        try:
            return src.read_text(encoding="utf-8")
        except OSError:
            return None

    def walk(src, prefix):
        src = src.resolve()
        if src in visited:
            return
        visited.add(src)
        text = read_text(src)
        if text is None:
            return
        for key in rust_functions(text):
            known.add("::".join(x for x in (prefix, key) if x))
        for match, _masked, _nc in _mod_matches(text):
            pathtext, name = match.group(1), match.group(2)
            child = "::".join(x for x in (prefix, name) if x)
            if pathtext:
                cand = (src.parent / pathtext).resolve()
                if cand.is_file():
                    walk(cand, child)
                continue
            if src.name in ("main.rs", "lib.rs", "mod.rs"):
                subdir = src.parent
            else:
                subdir = src.parent / src.stem
            for cand in (subdir / f"{name}.rs", subdir / name / "mod.rs"):
                if cand.is_file():
                    walk(cand, child)
                    break

    if root_file.is_file():
        walk(root_file, "")
    fallback = [] if after[0].endswith(".rs") else sorted(tdir.rglob("*.rs"))
    for src in fallback:
        if src.resolve() in visited:
            continue
        rel = src.relative_to(tdir)
        if rel.parts == ("main.rs",):
            pref = ""
        else:
            mods = list(rel.parts)
            if mods[-1] == "mod.rs":
                mods = mods[:-1]
            else:
                mods[-1] = mods[-1][:-3]
            pref = "::".join(mods)
        walk(src, pref)
    return known


def _rust_missing_names(listed, known):
    known_base = {name.split("::")[-1] for name in known}
    missing = []
    for name in listed:
        segs = name.split("::")
        if len(segs) == 1:
            ok = segs[0] in known_base
        else:
            ok = any("::".join(segs[j:]) in known for j in range(len(segs)))
        if not ok:
            missing.append(name)
    return sorted(missing)


def _rust_gate13(run_root, pkg, target, base_text, head_text, timeout, base_names, target_file,
                 path):
    errors = []
    target_file.parent.mkdir(parents=True, exist_ok=True)
    _write_rust_file(run_root, path, base_text, 1)
    started = time.monotonic()
    listed, lerr = _rust_list_names(run_root, pkg, target, timeout)
    print(f"PASS rust gate1 list elapsed={time.monotonic() - started:.1f}s", flush=True)
    gate1_compile_parts = []
    if lerr:
        if "could not compile" in str(lerr):
            gate1_compile_parts.append(lerr)
        else:
            errors.append(f"gate 1: {lerr}")
    else:
        known = _rust_target_known(run_root, path, target_file, base_text)
        missing = _rust_missing_names(listed, known)
        if missing:
            errors.append("gate 1: compiled test names missing from source: " + ", ".join(missing))
        base_names = [n for n in base_names
                      if any(x == n or x.endswith("::" + n) for x in listed)]
    started = time.monotonic()
    g1 = _rust_run(run_root, target_file, pkg, target, timeout)
    print(f"PASS rust gate1 run elapsed={time.monotonic() - started:.1f}s", flush=True)
    if g1.get("error"):
        if "could not compile" in str(g1["error"]):
            gate1_compile_parts.append(g1["error"])
        else:
            if pathlib.Path(str(target_file)).name.startswith("os_"):
                print(f"OLD_TESTS_OS_SKIP {target_file}: cannot compile on this system: {g1['error']}")
            errors.append(f"gate 1: {g1['error']}")
            return errors, True, base_names, False
    elif not gate1_compile_parts:
        for name in base_names:
            if _case_for(g1["cases"], name, path, run_root) is not True:
                errors.append(f"gate 1: old test {name} did not pass on new code")
    _write_rust_file(run_root, path, head_text, 2)
    started = time.monotonic()
    listed3, lerr3 = _rust_list_names(run_root, pkg, target, timeout)
    print(f"PASS rust gate3 list elapsed={time.monotonic() - started:.1f}s", flush=True)
    g3_ok = not lerr3
    if lerr3:
        errors.append(f"gate 3: {lerr3}")
    else:
        known = _rust_target_known(run_root, path, target_file, head_text)
        missing = _rust_missing_names(listed3, known)
        if missing:
            errors.append("gate 3: compiled test names missing from source: " + ", ".join(missing))
    started = time.monotonic()
    g3 = _rust_run(run_root, target_file, pkg, target, timeout)
    print(f"PASS rust gate3 run elapsed={time.monotonic() - started:.1f}s", flush=True)
    if g3.get("error"):
        g3_ok = False
        errors.append(f"gate 3: {g3['error']}")
    else:
        for name in base_names:
            if _case_for(g3["cases"], name, path, run_root) is not True:
                errors.append(f"gate 3: old test {name} did not pass in PR file")
    if gate1_compile_parts:
        gate1_compile = " | ".join(str(x) for x in gate1_compile_parts)
        if g3_ok:
            code_match = re.search(r"\bE\d{4}\b", gate1_compile)
            code = code_match.group(0) if code_match else "E0000"
            print(f"第一关没跑：老测试配新代码编译不过，改由第 2、3 关守（{path} {code}）",
                  flush=True)
            errors.append(
                f"gate 1: 老测试配新代码编译不过，第 2、3 关照跑了；"
                f"要人看过老测试的改动再贴 test-change-ok（{path} {code}）")
            return errors, False, base_names, True
        errors.insert(0, f"gate 1: {gate1_compile}")
        return errors, True, base_names, False
    return errors, False, base_names, False


_ASSERT_LINE_RE = re.compile(
    r"(?P<attrs>(?:\s*#\[[^\]]*\]\s*)*)\s*"
    r"(?P<call>(?:debug_)?assert(?:_eq|_ne|_matches)?!\s*\()")


def _rust_assertion_nodes(text, fn):
    masked = _mask_rust(text)
    comments_kept = _mask_rust(text, keep_strings=True)
    zero = _rust_zero_depth_lines(text, fn)
    out = []
    pos = fn["brace"] + 1
    end = fn["end"]
    while pos < end:
        line_no = text.count("\n", 0, pos) + 1
        line_end = text.find("\n", pos, end)
        if line_end == -1:
            line_end = end
        if line_no in zero:
            line_masked = masked[pos:line_end]
            match = _ASSERT_LINE_RE.match(line_masked)
            if match:
                call_rel = match.start("call")
                start = pos + call_rel
                open_i = masked.find("(", start, line_end)
                depth = 0
                j = open_i
                while j < end:
                    if masked[j] == "(":
                        depth += 1
                    elif masked[j] == ")":
                        depth -= 1
                        if depth == 0:
                            j += 1
                            break
                    j += 1
                call_end = j
                if j < end and masked[j:j + 1] == ";":
                    j += 1
                normalized = _rust_norm(comments_kept[start:j])
                out.append({"line": line_no, "norm": normalized, "start": start,
                            "call_end": call_end, "end": j})
                pos = j
                continue
        pos = line_end + 1
    return out


def _ctx_norm(text):
    return re.sub(r"\s+", " ", text).strip()


def _brace_header(masked, kept, fn_brace, open_i):
    j = max(masked.rfind(ch, fn_brace + 1, open_i) for ch in ";{}")
    start = j + 1 if j >= fn_brace + 1 else fn_brace + 1
    return _ctx_norm(kept[start:open_i])


def _assertion_context(text, fn, node):
    masked = _mask_rust(text)
    kept = _mask_rust(text, keep_strings=True)
    stack = []
    i = fn["brace"] + 1
    while i < node["start"]:
        if masked[i] == "{":
            stack.append(_brace_header(masked, kept, fn["brace"], i))
        elif masked[i] == "}":
            if stack:
                stack.pop()
        i += 1
    line_start = text.rfind("\n", 0, node["start"]) + 1
    prefix = kept[line_start:node["start"]].strip()
    attrs = [_ctx_norm(prefix)] if prefix else []
    lines = kept.splitlines()
    idx = node["line"] - 2
    while idx >= 0:
        stripped = lines[idx].strip()
        if not stripped:
            idx -= 1
            continue
        if stripped.startswith("#[") and stripped.endswith("]"):
            attrs.append(_ctx_norm(stripped))
            idx -= 1
            continue
        break
    return tuple(stack) + (("attrs", tuple(attrs)) if attrs else ())


def _match_test_fn(fns, name):
    fn = fns.get(name)
    if fn is not None:
        return fn
    matches = [v for k, v in fns.items() if k.endswith("::" + name)]
    return matches[0] if len(matches) == 1 else None


def _matched_assertions(base_text, head_text, name):
    bfn = _match_test_fn(rust_functions(base_text), name)
    hfn = _match_test_fn(rust_functions(head_text), name)
    if bfn is None or hfn is None:
        return bfn, hfn, [], []
    old_nodes = _rust_assertion_nodes(base_text, bfn)
    head_nodes = _rust_assertion_nodes(head_text, hfn)
    pairs, cursor = [], 0
    for old in old_nodes:
        found = None
        for k in range(cursor, len(head_nodes)):
            if head_nodes[k]["norm"] == old["norm"]:
                found = head_nodes[k]
                cursor = k + 1
                break
        if found is None:
            return bfn, hfn, [], []
        pairs.append((old, found))
    return bfn, hfn, old_nodes, [(old, new) for old, new in pairs]


def _rust_condition_extras(base_text, head_text, base_names):
    extras = []
    for name in base_names:
        bfn, hfn, old_nodes, pairs = _matched_assertions(base_text, head_text, name)
        if not old_nodes or bfn.get("should_panic") or hfn.get("should_panic"):
            continue
        for idx, (old, new) in enumerate(pairs):
            if idx == 0 or idx == len(pairs) - 1:
                continue
            if (_assertion_context(base_text, bfn, old)
                    != _assertion_context(head_text, hfn, new)):
                extras.append((name, old, new))
    return extras


def _rust_edits(head_text, base_text, base_names, pick):
    base_fns = rust_functions(base_text)
    head_fns = rust_functions(head_text)
    errors = []
    edits = []
    for name in base_names:
        bfn = base_fns.get(name)
        hfn = head_fns.get(name)
        if hfn is None:
            matches = [v for k, v in head_fns.items() if k.endswith("::" + name)]
            if len(matches) == 1:
                hfn = matches[0]
        if bfn is None or hfn is None:
            errors.append(f"gate 2: old test {name} missing from PR version")
            continue
        if bfn["should_panic"]:
            if (not hfn.get("should_panic")
                    or hfn.get("should_panic_sig") != bfn.get("should_panic_sig")):
                errors.append(f"gate 2: old should_panic attribute changed in {name}")
                continue
            edits.append(("body", hfn))
            continue
        old_asserts = _rust_assertion_nodes(base_text, bfn)
        if old_asserts:
            asserts = _rust_assertion_nodes(head_text, hfn)
            pairs = []
            cursor = 0
            for old in old_asserts:
                match = None
                for k in range(cursor, len(asserts)):
                    if asserts[k]["norm"] == old["norm"]:
                        match = asserts[k]
                        cursor = k + 1
                        break
                if match is None:
                    errors.append(
                        f"gate 2: old assertion removed/moved in {name}: line {old['line']}")
                    break
                pairs.append(match)
            if len(pairs) != len(old_asserts):
                continue
            node = pairs[0] if pick == "first" else pairs[-1]
            edits.append(("assert", node))
        else:
            body = _rust_body_lines(head_text, hfn)
            if not body:
                errors.append(f"gate 2: old test {name} has no old statement to plant before")
                continue
            line_no = (body[0] if pick == "first" else body[-1])[0]
            if line_no == hfn["line"] or line_no not in _rust_zero_depth_lines(head_text, hfn):
                edits.append(("inline", hfn))
            else:
                edits.append(("insert", line_no))
    return edits, errors


def _apply_rust_edits(text, edits):
    ops = []
    lines = text.splitlines(True)
    for kind, data in edits:
        if kind == "inline":
            pos = data["brace"] + 1
            ops.append((pos, pos, " " + CANARY + " "))
        elif kind == "body":
            start, end = data["brace"] + 1, data["end"]
            middle = text[start:end]
            blanked = re.sub(r"[^\n]", " ", middle)
            first = blanked.find("\n")
            if first == -1:
                repl = ' /* assert_eq!(1, 2, "canary") */ '
            else:
                repl = ' // assert_eq!(1, 2, "canary")' + blanked[first:]
            ops.append((start, end, repl))
        elif kind == "assert":
            node = data
            old_call = text[node["start"]:node["call_end"]]
            ops.append((node["start"], node["call_end"],
                        "{ " + CANARY + " " + old_call + " }"))
        elif kind == "insert":
            idx = max(0, min(len(lines), data - 1))
            pos = sum(len(line) for line in lines[:idx])
            source = lines[idx] if idx < len(lines) else ""
            indent = source[:len(source) - len(source.lstrip())]
            ops.append((pos, pos, indent + CANARY + "\n"))
    for start, end, repl in sorted(ops, key=lambda op: (op[0], op[1]), reverse=True):
        text = text[:start] + repl + text[end:]
    return text


@contextlib.contextmanager
def _rust_sandbox(root, checkout_ref, files, path, tmp):
    if root is None:
        run_root = pathlib.Path(tmp)
        for rel, body in (files or {}).items():
            _IO.safe_write(run_root, rel, body)
        yield run_root, run_root / path
        return
    wt = pathlib.Path(tmp) / "rustwt"
    proc = subprocess.run(["git", "-C", str(root), "worktree", "add", "--detach",
                           str(wt), checkout_ref or "HEAD"],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"git worktree add failed: {proc.stderr.strip()[:200]}")
    try:
        yield wt, wt / path
    finally:
        subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force", str(wt)],
                       capture_output=True, text=True, timeout=60)


def _rust_helper_assertions(text):
    masked = _mask_rust(text)
    test_braces = {fn["brace"] for fn in rust_functions(text).values()}
    out, seen = [], set()
    for m in re.finditer(r"\bfn\s+([A-Za-z_]\w*)\s*(?:<[^>{]*>)?\s*\(", masked):
        brace = masked.find("{", m.end())
        if brace < 0 or brace in test_braces:
            continue
        if masked.find(";", m.end(), brace) >= 0:
            continue
        end = _match_brace(text, brace)
        if end < 0:
            continue
        info = {"start": m.start(), "brace": brace, "end": end,
                "line": text.count("\n", 0, m.start()) + 1}
        for node in _rust_assertion_nodes(text, info):
            if node["start"] not in seen:
                seen.add(node["start"])
                out.append(node)
    out.sort(key=lambda n: n["start"])
    return out


def _rust_helper_defs(text):
    masked = _mask_rust(text)
    kept = _mask_rust(text, keep_strings=True)
    test_braces = {fn["brace"] for fn in rust_functions(text).values()}
    containers = []
    for m in re.finditer(r"\bmod\s+([A-Za-z_]\w*)\s*\{", masked):
        brace = masked.find("{", m.start())
        end = _match_brace(text, brace)
        if end >= 0:
            containers.append((brace, end, m.group(1)))
    for m in re.finditer(r"\bimpl\b([^{};]*)\{", masked):
        brace = masked.find("{", m.start())
        end = _match_brace(text, brace)
        if end >= 0:
            containers.append((brace, end, _rust_norm(kept[m.start():brace]).strip()))
    out = []
    for m in re.finditer(r"\bfn\s+([A-Za-z_]\w*)\s*(?:<[^>{]*>)?\s*\(", masked):
        brace = masked.find("{", m.end())
        if brace < 0 or brace in test_braces or masked.find(";", m.end(), brace) >= 0:
            continue
        end = _match_brace(text, brace)
        if end < 0:
            continue
        info = {"start": m.start(), "brace": brace, "end": end}
        assertions = _rust_assertion_nodes(text, info)
        scope = tuple(label for b, e, label in sorted(containers)
                      if b < m.start() and end <= e)
        out.append({"name": m.group(1), "scope": scope,
                    "body": _rust_norm(kept[m.start():end + 1]),
                    "has_assert": bool(assertions)})
    return out


def _rust_helpers_unchanged(base_text, head_text):
    old = _rust_helper_defs(base_text)
    old_helpers = [d for d in old if d["has_assert"]]
    if not old_helpers:
        return None
    names = {d["name"] for d in old_helpers}
    head = _rust_helper_defs(head_text)

    def rel(defs):
        return sorted((d["scope"], d["name"], d["body"])
                      for d in defs if d["name"] in names)

    return rel(old) == rel(head)


def _rust_helper_bombs(base_text, head_text):
    old = _rust_helper_assertions(base_text)
    if not old:
        return None, None
    head = _rust_helper_assertions(head_text)
    matched, cursor = [], 0
    for node in old:
        for idx in range(cursor, len(head)):
            if head[idx]["norm"] == node["norm"]:
                matched.append(head[idx])
                cursor = idx + 1
                break
    old_mod = _apply_rust_edits(base_text, [("assert", n) for n in old])
    head_mod = _apply_rust_edits(head_text, [("assert", n) for n in matched])
    return old_mod, head_mod


def rust_helper_round(base_text, head_text, path, files, timeout, root,
                      checkout_ref, base_ref, allowed_tests=()):
    old_mod, head_mod = _rust_helper_bombs(base_text, head_text)
    if old_mod is None:
        return []
    base_names = _rust_old_names(base_text, allowed_tests)
    if not base_names:
        return []
    if _rust_helpers_unchanged(base_text, head_text):
        print("帮手没动，跳过帮手那轮")
        return []
    def run_one(ref, text, use_files):
        try:
            with tempfile.TemporaryDirectory() as tmp:
                with _rust_sandbox(root, ref, use_files, path, tmp) as (run_root, target):
                    try:
                        pkg, target_name = rust_package_target(run_root, path)
                    except ValueError:
                        return set()
                    _write_rust_file(run_root, path, text, 21)
                    run = _rust_run(run_root, target, pkg, target_name, timeout)
                    if run.get("error"):
                        return set()
                    return {n for n in base_names
                            if _case_for(run["cases"], n, path, run_root) is False}
        except RuntimeError:
            return set()
    old_red = run_one(base_ref, old_mod, {} if root is not None else files)
    if not old_red:
        return []
    new_red = run_one(checkout_ref, head_mod, files)
    return [f"gate 2: old helper assertion no longer turns {name} red"
            for name in sorted(old_red - new_red)]


def rust_check(base_text, head_text, path, files, timeout, root,
               checkout_ref=None, allowed_tests=()):
    base_names = _rust_old_names(base_text, allowed_tests)
    if not base_names:
        return []
    errors = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            with _rust_sandbox(root, checkout_ref, files, path, tmp) as (run_root, target_file):
                try:
                    pkg, target = rust_package_target(run_root, path)
                except ValueError as exc:
                    return [f"gate 1: {exc}"]
                g13, broke, base_names, allow_gate2 = _rust_gate13(
                    run_root, pkg, target, base_text, head_text, timeout, base_names,
                    target_file, path)
                errors.extend(g13)
                if (broke or errors or not base_names) and not allow_gate2:
                    return errors
                if not base_names:
                    return errors
                for label, pick in (("first", "first"), ("last", "last")):
                    edits, edit_errors = _rust_edits(head_text, base_text, base_names, pick)
                    if edit_errors:
                        return errors + edit_errors
                    modified = _apply_rust_edits(head_text, edits)
                    _write_rust_file(run_root, path, modified, 3 if pick == "first" else 4)
                    started = time.monotonic()
                    run = _rust_run(run_root, target_file, pkg, target, timeout)
                    print(f"PASS rust gate2 {label} elapsed={time.monotonic() - started:.1f}s",
                          flush=True)
                    if run.get("error"):
                        errors.append(f"gate 2: {label} bomb run failed: {run['error']}")
                        return errors
                    not_red = [name for name in base_names
                               if _case_for(run["cases"], name, path, run_root) is not False]
                    for name in not_red:
                        errors.append(f"gate 2: {label} bomb did not turn {name} red")
                    if not_red:
                        return errors
                for seq, (name, old_node, head_node) in enumerate(
                        _rust_condition_extras(base_text, head_text, base_names), 7):
                    modified = _apply_rust_edits(head_text, [("assert", head_node)])
                    _write_rust_file(run_root, path, modified, seq)
                    run = _rust_run(run_root, target_file, pkg, target, timeout)
                    print(f"PASS rust gate2 cond {name}:{head_node['line']} "
                          f"elapsed={time.monotonic() - started:.1f}s", flush=True)
                    if run.get("error"):
                        errors.append(f"gate 2: condition bomb run failed: {run['error']}")
                        return errors
                    if _case_for(run["cases"], name, path, run_root) is not False:
                        errors.append(
                            f"gate 2: old assertion {name} line {head_node['line']} "
                            "no longer runs under its condition")
                        return errors
                return errors
    except RuntimeError as exc:
        return [f"gate 1: {exc}"]


def rust_check_control(base_text, path, files, timeout, root, checkout_ref, allowed_tests,
                       plan):
    base_names = _rust_old_names(base_text, allowed_tests)
    if not base_names:
        return []
    errors = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            with _rust_sandbox(root, checkout_ref, files, path, tmp) as (run_root, target_file):
                try:
                    pkg, target = rust_package_target(run_root, path)
                except ValueError as exc:
                    return [f"gate 1: {exc}"]

                def run_code(text, seq, selected):
                    _write_rust_file(run_root, path, text, seq)
                    return _rust_run(run_root, target_file, pkg, target, timeout, selected)

                if plan["gate1"]:
                    names = sorted(plan["gate1"])
                    run = run_code(base_text, 1, names)
                    if run.get("error"):
                        errors.append(f"gate 1: {run['error']}")
                    else:
                        for name in names:
                            if _case_for(run["cases"], name, path, run_root) is not True:
                                errors.append(f"gate 1: old test {name} did not pass on new code")
                if plan["gate3"]:
                    names = sorted(plan["gate3"])
                    run = run_code(base_text, 2, names)
                    if run.get("error"):
                        errors.append(f"gate 3: {run['error']}")
                    else:
                        for name in names:
                            if _case_for(run["cases"], name, path, run_root) is not True:
                                errors.append(f"gate 3: old test {name} did not pass in PR file")
                for label in ("first", "last"):
                    names = sorted(plan["bombs"][label])
                    if not names:
                        continue
                    edits, _edit_errors = _rust_edits(base_text, base_text, base_names, label)
                    modified = _apply_rust_edits(base_text, edits)
                    run = run_code(modified, 3 if label == "first" else 4, names)
                    if run.get("error"):
                        errors.append(f"gate 2: {label} bomb run failed: {run['error']}")
                    else:
                        for name in names:
                            if _case_for(run["cases"], name, path, run_root) is not False:
                                errors.append(f"gate 2: {label} bomb did not turn {name} red")
    except RuntimeError as exc:
        return [f"gate 1: {exc}"]
    return errors
