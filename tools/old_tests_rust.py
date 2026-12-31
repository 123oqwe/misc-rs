"""Rust old-test true-run support for tools/old_tests.py (#503/#413)."""
import contextlib
import functools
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


_MOD_RE = re.compile(
    r'(?:#\s*\[\s*path\s*=\s*"([^"]+)"\s*\]\s*)?'
    r'(?:pub(?:\s*\([^)]*\))?\s+)?mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*;')


def _mod_matches(text):
    masked = _mask_rust(text)
    no_comments = _mask_rust(text, keep_strings=True)
    for match in _MOD_RE.finditer(no_comments):
        pos = no_comments.find("mod", match.start(), match.end())
        if pos < 0 or masked[pos:pos + 3] != "mod":
            continue
        yield match, masked, no_comments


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


def _rust_test_attrs(line):
    stripped = line.strip()
    return bool(re.match(r"#\[\s*(?:tokio::)?test\b|#\[\s*should_panic\b", stripped))


def rust_test_names(text):
    return [name for name, info in rust_functions(text).items()
            if not info.get("ignore")]


def _match_brace(text, open_idx):
    masked = _mask_rust(text)
    depth = 0
    for j in range(open_idx, len(masked)):
        c = masked[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return j
    return -1
def _split_attr_args(text):
    out, cur, depth, quote = [], [], 0, None
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote: quote = None
            continue
        if ch in "\"'":
            quote = ch; cur.append(ch); continue
        if ch in "([{": depth += 1
        elif ch in ")]}": depth -= 1
        if ch == "," and depth == 0:
            item = "".join(cur).strip()
            if item: out.append(item)
            cur = []
        else:
            cur.append(ch)
    item = "".join(cur).strip()
    if item: out.append(item)
    return out

def _test_attr(stripped):
    match = re.match(r"#\[\s*(.+?)\s*\]\s*$", stripped, re.S)
    if not match:
        return ""
    inner = match.group(1).strip()
    m = re.fullmatch(r"(?:r#)?cfg_attr\s*\((.*)\)", inner, re.S)
    if m:
        parts = _split_attr_args(m.group(1))
        for part in parts[1:]:
            attr = _test_attr("#[" + part + "]")
            if attr: return attr
        return ""
    head = inner.split("(", 1)[0].strip()
    parts = [part.strip() for part in head.split("::") if part.strip()]
    if not parts:
        return ""
    last = parts[-1]
    if last.startswith("r#"):
        last = last[2:]
    if last in ("test", "should_panic", "ignore"):
        return last
    return ""


def _should_panic_sig(attr_text):
    match = re.match(r"\s*#\[\s*(.+?)\s*\]\s*$", attr_text, re.S)
    if not match:
        return ""
    inner = re.sub(r"\br#should_panic\b", "should_panic", match.group(1).strip())
    return re.sub(r'\s+(?=(?:[^"]*"[^"]*")*[^"]*$)', "", inner)


def _macro_generated_functions(text, masked, result):
    defs = []
    for m in re.finditer(r"\bmacro_rules!\s+([A-Za-z_]\w*)\s*\{", masked):
        open_i = masked.find("{", m.end() - 1)
        end = _match_brace(text, open_i) if open_i >= 0 else -1
        if end < 0:
            continue
        defs.append((m.group(1), m.start(), open_i, end))
    spans = [(a, e) for _n, a, _o, e in defs]
    pat = (r"#\[\s*(?:tokio::)?test(?:\s*\([^]]*\))?\s*\]\s*"
           r"(?:#\[[^\]]*\]\s*)*"
           r"(?:pub\s+)?(?:async\s+)?fn\s+\$([A-Za-z_]\w*)\s*\(")
    for name, _start, open_i, end in defs:
        block = masked[open_i + 1:end]
        off = open_i + 1
        for tm in re.finditer(pat, block):
            brace_rel = block.find("{", tm.end())
            if brace_rel < 0:
                continue
            brace = off + brace_rel
            fn_end = _match_brace(text, brace)
            if fn_end < 0:
                continue
            inv = re.compile(r"\b" + re.escape(name) +
                             r"\s*!\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)")
            for im in inv.finditer(masked):
                if any(a <= im.start() <= e for a, e in spans):
                    continue
                tname = im.group(1)
                if tname not in result:
                    result[tname] = {
                        "start": brace, "brace": brace, "end": fn_end,
                        "line": text.count("\n", 0, brace) + 1,
                        "should_panic": False, "should_panic_sig": "", "ignore": False}


def rust_functions(text):
    lines = text.splitlines(True)
    offsets = []
    pos = 0
    for line in lines:
        offsets.append(pos)
        pos += len(line)
    masked = _mask_rust(text)
    attrs = []
    i, n = 0, len(masked)
    while True:
        j = masked.find("#[", i)
        if j < 0:
            break
        k, depth = j + 2, 1
        while k < n and depth:
            if masked[k] == "[":
                depth += 1
            elif masked[k] == "]":
                depth -= 1
            k += 1
        if depth:
            break
        attrs.append((j, k, masked[j:k], text[j:k]))
        i = k
    code = list(masked)
    attrs_by_line = {}
    for start, end, attr_masked, attr_raw in attrs:
        for p in range(start, end):
            if code[p] != "\n":
                code[p] = " "
        end_line = text.count("\n", 0, max(0, end - 1))
        attrs_by_line.setdefault(end_line, []).append((attr_masked, attr_raw))
    code_lines = "".join(code).splitlines(True)
    result = {}
    pending_test = False
    pending_should = False
    pending_ignore = False
    pending_sig = ""
    mods = []
    for idx, line in enumerate(lines):
        code_line = code_lines[idx] if idx < len(code_lines) else ""
        stripped = code_line.strip()
        indent = len(line) - len(line.lstrip())
        while mods and stripped.startswith("}") and indent <= mods[-1][0]:
            mods.pop()
        mmod = re.match(r"(?:pub\s+)?mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{", stripped)
        if mmod and stripped.count("{") > stripped.count("}"):
            mods.append((indent, mmod.group(1)))
        for attr_masked, attr_raw in attrs_by_line.get(idx, []):
            kind = _test_attr(attr_masked.strip())
            if kind == "should_panic":
                pending_should = True
                pending_test = True
                pending_sig = _should_panic_sig(attr_raw.strip())
            elif kind == "ignore":
                pending_ignore = True
            elif kind == "test":
                pending_test = True
        if not stripped:
            continue
        m = re.match(r"(?:pub\s+)?(?:async\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)", stripped)
        if m and pending_test:
            fname = "::".join([x[1] for x in mods] + [m.group(1)])
            start = offsets[idx] + m.start()
            brace = masked.find("{", start)
            if brace == -1:
                pending_test = False
                pending_should = False
                pending_ignore = False
                pending_sig = ""
                continue
            end = _match_brace(text, brace)
            if end == -1:
                end = len(text) - 1
            result[fname] = {"start": offsets[idx], "brace": brace, "end": end,
                             "line": idx + 1, "should_panic": pending_should,
                             "should_panic_sig": pending_sig,
                             "ignore": pending_ignore}
            pending_test = False
            pending_should = False
            pending_ignore = False
            pending_sig = ""
    _macro_generated_functions(text, masked, result)
    return result

@functools.lru_cache(maxsize=16)
def _mask_rust(text, keep_strings=False):
    out = list(text)
    n = len(text)

    def blank(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    i = 0
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i + 2); j = n if j == -1 else j
            blank(i, j); i = j; continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j, depth = i + 2, 1
            while j < n and depth:
                if text.startswith("/*", j): depth += 1; j += 2
                elif text.startswith("*/", j): depth -= 1; j += 2
                else: j += 1
            blank(i, j); i = j; continue
        if c in "rbc" and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            m = re.match(r"(?:br|cr|r)(#*)\"", text[i:])
            if m:
                end = '"' + m.group(1)
                j = text.find(end, i + m.end()); j = n if j == -1 else j + len(end)
                if not keep_strings: blank(i, j)
                i = j; continue
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\": j += 2
                elif text[j] == '"': j += 1; break
                else: j += 1
            if not keep_strings: blank(i, j)
            i = j; continue
        if c == "'":
            mc = re.match(r"'(?:\\x[0-9A-Fa-f]{2}|\\u\{[0-9A-Fa-f_]+\}|\\.|[^'\\\n])'", text[i:])
            if mc:
                if not keep_strings: blank(i, i + mc.end())
                i += mc.end(); continue
        i += 1
    return "".join(out)


@functools.lru_cache(maxsize=16)
def _file_zero_depth(text):
    masked = _mask_rust(text)
    paren = bracket = 0
    braces = []
    zero = set()
    line = 1
    block_kw = re.compile(r"\b(?:fn|if|else|for|while|loop|match|unsafe|async|try|impl|mod)\b")
    for i, c in enumerate(masked):
        if c == "\n":
            line += 1
            if paren == 0 and bracket == 0 and (not braces or braces[-1]):
                zero.add(line)
            continue
        if c == "(": paren += 1
        elif c == ")": paren = max(0, paren - 1)
        elif c == "[": bracket += 1
        elif c == "]": bracket = max(0, bracket - 1)
        elif c == "{":
            ls = masked.rfind("\n", 0, i) + 1
            prefix = masked[ls:i]
            is_block = ((not prefix.strip()) or bool(block_kw.search(prefix))
                        or prefix.rstrip().endswith(("=>", ")", "]", "|")))
            if "macro_rules!" in prefix or prefix.rstrip().endswith("!"):
                is_block = False
            if (re.search(r"[A-Za-z0-9_]\s*$", prefix) and not block_kw.search(prefix)
                    and not prefix.rstrip().endswith("=>")):
                is_block = False
            braces.append(is_block)
        elif c == "}":
            if braces: braces.pop()
    return zero


def _rust_zero_depth_lines(text, fn):
    return _file_zero_depth(text)
def _rust_assertion_lines(text, fn):
    masked = _mask_rust(text)
    comments_kept = _mask_rust(text, keep_strings=True)
    zero = _rust_zero_depth_lines(text, fn)
    lines = text.splitlines()
    base_line = text.count("\n", 0, fn["brace"] + 1) + 1
    out = []
    pos = fn["brace"] + 1
    end = fn["end"]
    while pos < end:
        line_no = text.count("\n", 0, pos) + 1
        line_end = text.find("\n", pos, end)
        if line_end == -1:
            line_end = end
        line = lines[line_no - 1] if line_no - 1 < len(lines) else ""
        if line_no in zero and re.match(r"^\s*(?:debug_)?assert(?:_eq|_ne|_matches)?!\s*\(", masked[pos:line_end]):
            open_i = masked.find("(", pos, line_end)
            depth = 0
            j = open_i
            while j < end:
                if masked[j] == "(": depth += 1
                elif masked[j] == ")":
                    depth -= 1
                    if depth == 0:
                        j += 1
                        break
                j += 1
            if j < end and masked[j:j + 1] == ";":
                j += 1
            normalized = re.sub(r"\s+", "", comments_kept[pos:j])
            out.append((line_no, normalized))
            pos = j
            continue
        pos = line_end + 1
    return out
def _rust_body_lines(text, fn):
    body = text[fn["brace"] + 1:fn["end"]]
    base_line = text.count("\n", 0, fn["brace"] + 1) + 1
    out = []
    for offset, line in enumerate(body.splitlines(), base_line):
        stripped = line.strip()
        if stripped and not stripped.startswith("//") and stripped not in ("{", "}"):
            out.append((offset, line))
    return out


def _insert_before_line(text, line_no, payload):
    lines = text.splitlines(True)
    idx = max(0, min(len(lines), line_no - 1))
    source = lines[idx] if idx < len(lines) else ""
    indent = source[:len(source) - len(source.lstrip())]
    lines.insert(idx, indent + payload + "\n")
    return "".join(lines)


def _empty_body(text, fn):
    middle = text[fn["brace"] + 1:fn["end"]]
    blanked = re.sub(r"[^\n]", " ", middle)
    marker = '// assert_eq!(1, 2, "canary")'
    first = blanked.find("\n")
    if first == -1:
        return (text[:fn["brace"] + 1] + ' /* assert_eq!(1, 2, "canary") */ '
                + text[fn["end"]:])
    return text[:fn["brace"] + 1] + " " + marker + blanked[first:] + text[fn["end"]:]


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
    cfg = root / ".config" / "nextest.toml"
    text = cfg.read_text(encoding="utf-8") if cfg.is_file() else ""
    lines = text.splitlines()
    _set_toml_value(lines, ("profile", "ci"), "fail-fast", "false")
    _set_toml_value(lines, ("profile", "ci", "junit"), "path", '"junit.xml"')
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run_capture(cmd, cwd, timeout, env=None):
    try:
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, start_new_session=True, env=env)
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


def _rust_run(root, path, pkg, target, timeout):
    root = pathlib.Path(root)
    _ensure_ci_config(root)
    junit = root / "target" / "nextest" / "ci" / "junit.xml"
    if junit.exists():
        junit.unlink()
    cmd = ["cargo", "nextest", "run", "-p", pkg, "--test", target, "--profile", "ci"]
    if _has_feature(root, pkg, "testkit"):
        cmd += ["--features", "testkit"]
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


def _case_for(cases, name, path=None):
    qualified = name
    if path:
        prefix = _rust_module_prefix(path)
        if prefix and not name.startswith(prefix + "::"):
            qualified = prefix + "::" + name
    if qualified in cases:
        return cases[qualified]
    if name in cases:
        return cases[name]
    hits = [val for key, val in cases.items()
            if key == qualified or key.endswith("::" + qualified)]
    return hits[0] if len(hits) == 1 else None


def _write_rust_file(path, text, seq=1):
    time.sleep(1.1)
    path.write_text(text, encoding="utf-8")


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


def _rust_module_prefix(path):
    parts = pathlib.Path(path).parts
    if "tests" not in parts:
        return ""
    ti = max(i for i, p in enumerate(parts) if p == "tests")
    after = parts[ti + 1:]
    if len(after) <= 1 or after[0].endswith(".rs"):
        return ""
    rel = after[1:]
    mods = []
    for idx, part in enumerate(rel):
        if part.endswith(".rs"):
            stem = part[:-3]
            if idx != len(rel) - 1:
                return ""
            if stem not in ("main", "mod"):
                mods.append(stem)
        else:
            mods.append(part)
    return "::".join(mods)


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
    _write_rust_file(target_file, base_text, 1)
    started = time.monotonic()
    listed, lerr = _rust_list_names(run_root, pkg, target, timeout)
    print(f"PASS rust gate1 list elapsed={time.monotonic() - started:.1f}s", flush=True)
    if lerr:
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
        if pathlib.Path(str(target_file)).name.startswith("os_"):
            print(f"OLD_TESTS_OS_SKIP {target_file}: cannot compile on this system: {g1['error']}")
        return [f"gate 1: {g1['error']}"], True, base_names
    for name in base_names:
        if _case_for(g1["cases"], name, path) is not True:
            errors.append(f"gate 1: old test {name} did not pass on new code")
    _write_rust_file(target_file, head_text, 2)
    started = time.monotonic()
    listed, lerr = _rust_list_names(run_root, pkg, target, timeout)
    print(f"PASS rust gate3 list elapsed={time.monotonic() - started:.1f}s", flush=True)
    if lerr:
        errors.append(f"gate 3: {lerr}")
    else:
        known = _rust_target_known(run_root, path, target_file, head_text)
        missing = _rust_missing_names(listed, known)
        if missing:
            errors.append("gate 3: compiled test names missing from source: " + ", ".join(missing))
    started = time.monotonic()
    g3 = _rust_run(run_root, target_file, pkg, target, timeout)
    print(f"PASS rust gate3 run elapsed={time.monotonic() - started:.1f}s", flush=True)
    if g3.get("error"):
        errors.append(f"gate 3: {g3['error']}")
    else:
        for name in base_names:
            if _case_for(g3["cases"], name, path) is not True:
                errors.append(f"gate 3: old test {name} did not pass in PR file")
    return errors, False, base_names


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
        old_asserts = _rust_assertion_lines(base_text, bfn)
        if old_asserts:
            asserts = _rust_assertion_lines(head_text, hfn)
            pairs = []
            cursor = 0
            for old_ln, old_norm in old_asserts:
                match = None
                for k in range(cursor, len(asserts)):
                    if asserts[k][1] == old_norm:
                        match = asserts[k]
                        cursor = k + 1
                        break
                if match is None:
                    errors.append(f"gate 2: old assertion removed/moved in {name}: line {old_ln}")
                    break
                pairs.append(match)
            if len(pairs) != len(old_asserts):
                continue
            line_no = (pairs[0] if pick == "first" else pairs[-1])[0]
            safe = _rust_zero_depth_lines(head_text, hfn)
            if line_no == hfn["line"] or line_no not in safe:
                edits.append(("inline", hfn))
            else:
                edits.append(("insert", line_no))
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
            dest = run_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(body, encoding="utf-8")
        target_file = run_root / path
        target_file.parent.mkdir(parents=True, exist_ok=True)
        yield run_root, target_file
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


def _rust_code_lines(text):
    lines = _mask_rust(text, keep_strings=True).splitlines()
    return [line.strip() for line in lines if line.strip()]


def _rust_old_lines_present(old_lines, new_lines):
    idx = 0
    for line in new_lines:
        if idx < len(old_lines) and line == old_lines[idx]:
            idx += 1
    return idx == len(old_lines)


def rust_check(base_text, head_text, path, files, timeout, root,
               checkout_ref=None, allowed_tests=()):
    base_names = _rust_old_names(base_text, allowed_tests)
    if not base_names:
        old_lines = _rust_code_lines(base_text)
        if old_lines and not _rust_old_lines_present(
                old_lines, _rust_code_lines(head_text)):
            return [f"gate 1: no old tests discovered in {path}, old code changed or reordered"]
        return []
    errors = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            with _rust_sandbox(root, checkout_ref, files, path, tmp) as (run_root, target_file):
                try:
                    pkg, target = rust_package_target(run_root, path)
                except ValueError as exc:
                    return [f"gate 1: {exc}"]
                g13, broke, base_names = _rust_gate13(run_root, pkg, target, base_text, head_text,
                                                      timeout, base_names, target_file, path)
                errors.extend(g13)
                if broke or errors or not base_names:
                    return errors
                for label, pick in (("first", "first"), ("last", "last")):
                    edits, edit_errors = _rust_edits(head_text, base_text, base_names, pick)
                    if edit_errors:
                        return errors + edit_errors
                    modified = _apply_rust_edits(head_text, edits)
                    _write_rust_file(target_file, modified, 3 if pick == "first" else 4)
                    started = time.monotonic()
                    run = _rust_run(run_root, target_file, pkg, target, timeout)
                    print(f"PASS rust gate2 {label} elapsed={time.monotonic() - started:.1f}s",
                          flush=True)
                    if run.get("error"):
                        errors.append(f"gate 2: {label} bomb run failed: {run['error']}")
                        return errors
                    not_red = [name for name in base_names
                               if _case_for(run["cases"], name, path) is not False]
                    if not_red:
                        base_edits, _be = _rust_edits(base_text, base_text, base_names, pick)
                        base_mod = _apply_rust_edits(base_text, base_edits)
                        _write_rust_file(target_file, base_mod, 5 if pick == "first" else 6)
                        brun = _rust_run(run_root, target_file, pkg, target, timeout)
                        for name in not_red:
                            if _case_for(brun.get("cases", {}), name, path) is False:
                                errors.append(f"gate 2: {label} bomb did not turn {name} red")
                            else:
                                print(f"OLD_TESTS_RUST_NOOP {name}: base test also did not execute canary")
                    if errors:
                        return errors
                return errors
    except RuntimeError as exc:
        return [f"gate 1: {exc}"]
