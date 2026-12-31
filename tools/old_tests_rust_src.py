"""Read-only Rust source scanning helpers for tools/old_tests_rust.py (#512)."""
import functools
import pathlib
import re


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


def _rust_norm(text):
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
            continue
        if c in "rbc" and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            m = re.match(r"(?:br|cr|r)(#*)\"", text[i:])
            if m:
                end = '"' + m.group(1)
                j = text.find(end, i + m.end())
                j = n if j == -1 else j + len(end)
                out.append(text[i:j])
                i = j
                continue
        if c == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                elif text[j] == '"':
                    j += 1
                    break
                else:
                    j += 1
            out.append(text[i:j])
            i = j
            continue
        if c == "'":
            m = re.match(r"'(?:\\x[0-9A-Fa-f]{2}|\\u\{[0-9A-Fa-f_]+\}|\\.|[^'\\\n])'",
                         text[i:])
            if m:
                out.append(text[i:i + m.end()])
                i += m.end()
                continue
        out.append(c)
        i += 1
    return "".join(out)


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
            normalized = _rust_norm(comments_kept[pos:j])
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


def _declared_module_prefix(run_root, path):
    root = pathlib.Path(run_root)
    parts = pathlib.Path(path).parts
    if "tests" not in parts:
        return None
    ti = max(i for i, p in enumerate(parts) if p == "tests")
    after = parts[ti + 1:]
    if not after or after[0].endswith(".rs"):
        return ""
    tdir = root.joinpath(*parts[:ti + 2])
    root_file = tdir / "main.rs"
    if not root_file.is_file():
        return None
    target = (root / path).resolve()
    found = []
    seen = set()
    def walk(src, mods):
        src = src.resolve()
        if src in seen:
            return
        seen.add(src)
        if src == target:
            found.append(tuple(mods))
            return
        try:
            text = src.read_text(encoding="utf-8")
        except OSError:
            return
        for match, _m, _nc in _mod_matches(text):
            pathtext, name = match.group(1), match.group(2)
            if pathtext:
                cand = (src.parent / pathtext).resolve()
            else:
                sub = (src.parent if src.name in ("main.rs", "lib.rs", "mod.rs")
                       else src.parent / src.stem)
                cand = (sub / f"{name}.rs").resolve()
                if not cand.is_file():
                    cand = (sub / name / "mod.rs").resolve()
            if cand.is_file():
                walk(cand, mods + [name])
    walk(root_file, [])
    if found:
        return "::".join(found[0])
    return None


def _rust_module_prefix(path, root=None):
    if root is not None:
        declared = _declared_module_prefix(root, path)
        if declared is not None:
            return declared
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
