"""查这次新加、改过的代码是否守住 docs/proposals/p15/12-coding.md 的机器可查规矩。
用法：python3 -I tools/check_code.py --base <主干> --head HEAD [--root <仓库>]
现有超标登记在 docs/proposals/p15/12-coding-baseline.json，只许减、不许加。
退出码：0 过，1 有不合规，2 自己没跑成。
"""
import argparse
import ast
import difflib
import json
import pathlib
import re
import runpy
import subprocess
import sys


BASELINE = "docs/proposals/p15/12-coding-baseline.json"
CP = runpy.run_path(str(pathlib.Path(__file__).resolve().with_name("check_paths.py")))


def _git(root, *args):
    return subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=root,
                          capture_output=True, text=True)


def _git_bytes(root, *args):
    return subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=root,
                          capture_output=True)


def _show(root, rev, path):
    r = _git(root, "show", f"{rev}:{path}")
    return r.stdout if r.returncode == 0 else None


def _source_lines(text):
    if not text:
        return []
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def _changed(root, base, head):
    for ref in (base, head):
        if _git(root, "rev-parse", "--verify", "--quiet", ref).returncode:
            raise RuntimeError(f"找不到提交或分支：{ref}")
    r = _git(root, "rev-list", "--parents", "-n1", head)
    parents = r.stdout.split()[1:]
    mb = _git(root, "merge-base", base, head).stdout.strip()
    use_base = mb or (parents[0] if parents else base)
    diff = _git_bytes(root, "-c", "diff.interHunkContext=0", "-c", "diff.suppressBlankEmpty=false",
                      "diff", "--unified=0", "--inter-hunk-context=0", "--no-color",
                      "--no-renames", use_base, head)
    if diff.returncode:
        raise RuntimeError(diff.stderr.decode("utf-8", "replace").strip() or "git diff failed")
    files = {}
    removed = {}
    cur = None
    line_no = 0
    h_plus, h_minus = [], []
    remaining_old = remaining_new = 0
    def flush():
        for (p, ln, _x), old in zip(h_plus, h_minus):
            removed[(p, ln)] = old
    for line in diff.stdout.decode("utf-8", "surrogateescape").split("\n"):
        if remaining_old > 0 or remaining_new > 0:
            if line.startswith("\\"):
                continue
            if line.startswith("+"):
                content = line[1:]
                if content.endswith("\r"):
                    content = content[:-1]
                if cur is not None:
                    files[cur].append((line_no, content))
                    h_plus.append((cur, line_no, content))
                line_no += 1
                remaining_new -= 1
            elif line.startswith("-"):
                content = line[1:]
                if content.endswith("\r"):
                    content = content[:-1]
                h_minus.append(content)
                remaining_old -= 1
            elif line.startswith(" ") or line == "":
                line_no += 1
                remaining_old -= 1
                remaining_new -= 1
            continue
        if line.startswith("+++ "):
            flush(); h_plus, h_minus = [], []
            if line.startswith("+++ b/"):
                cur = line[6:]
                files.setdefault(cur, [])
            else:
                cur = None
        elif line.startswith("--- "):
            continue
        elif line.startswith("@@ "):
            flush(); h_plus, h_minus = [], []
            m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            if m:
                line_no = int(m.group(3))
                remaining_old = int(m.group(2)) if m.group(2) is not None else 1
                remaining_new = int(m.group(4)) if m.group(4) is not None else 1
            else:
                m = re.search(r"\+(\d+)(?:,\d+)?", line)
                line_no = int(m.group(1)) if m else 0
                remaining_old = remaining_new = 0
    flush()
    return use_base, {p: v for p, v in files.items() if v}, removed


def _shell_sub_end(line, start):
    depth, i, quote = 1, start, None
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\" and quote in ('"', '`') and i + 1 < len(line):
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c == "\\" and i + 1 < len(line):
            i += 2
            continue
        if c in ("'", '"', '`'):
            quote = c
            i += 1
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(line)


def _shell_sleep_arg(line, i, stop):
    while True:
        while i < stop and line[i] in " \t":
            i += 1
        if line.startswith("--", i):
            i += 2
            continue
        if i < stop and line[i] in "<>":
            while i < stop and line[i] in "<>":
                i += 1
            while i < stop and line[i] in " \t":
                i += 1
            while i < stop and line[i] not in " \t\r\n;&|(){}<>!":
                i += 1
            continue
        break
    if i < stop and (line[i] == "`" or line.startswith("$(", i)):
        return True
    if i < stop and line[i] == "(":
        i += 1
        while i < stop and line[i] in " \t":
            i += 1
    if i >= stop:
        return False
    if line[i] in "0123456789.$":
        return True
    if line[i] in ("'", '"'):
        quote = line[i]
        j = line.find(quote, i + 1, stop)
        if j < 0:
            return False
        k = i + 1
        while k < j and line[k] in " \t":
            k += 1
        return k < j and line[k] in "0123456789.$"
    return False


def _cmd_is_sleep(word):
    return word.rsplit("/", 1)[-1] == "sleep"


# 只管照平常写法写的 sleep：引号外的 sleep <时长>，带常见前缀、重定向、
# 命令替换的也算。故意拐弯的写法（把名字拆开、用变量拼、eval）不管，靠看代码的人。
def _scan_region(line, start, stop):
    return _ShellScan(line).scan(start, stop)


class _ShellScan:
    EXEMPT = ("echo", "printf", "grep", "sed", "awk", "cat")

    def __init__(self, line):
        self.line = line
        self.stop = len(line)
        self.cmd = None
        self.wrapper = None
        self.skip_next = False
        self.timeout_dur = False

    def accept(self, word, pos):
        if self.cmd is None:
            if self.wrapper == "timeout":
                if word.startswith("-"):
                    if word in ("-s", "-k", "--signal", "--kill-after"):
                        self.skip_next = True
                    return False
                if self.skip_next:
                    self.skip_next = False
                    return False
                if self.timeout_dur:
                    self.timeout_dur = False
                    self.wrapper = None
                    return False
            if self.wrapper == "env" and (word.startswith("-") or re.match(r"^[A-Za-z_]\w*=", word)):
                return False
            if word in ("env", "time", "nohup", "timeout"):
                self.wrapper = word
                if word == "timeout":
                    self.timeout_dur = True
                return False
            if word in ("do", "then", "else", "if", "elif", "while", "until", "case", "esac", "in"):
                return False
            if self.wrapper:
                self.wrapper = None
            if re.match(r"^[A-Za-z_]\w*=", word) or word.startswith("-"):
                return False
            self.cmd = word
        if _cmd_is_sleep(word) and self.cmd not in self.EXEMPT and _shell_sleep_arg(self.line, pos, self.stop):
            return True
        return False

    def _single(self, i, stop):
        j = self.line.find("'", i + 1, stop)
        if j < 0:
            j = stop
        elif self.cmd is None and self.accept(self.line[i + 1:j], j + 1):
            return j + 1, True
        return j + 1, False

    def _backtick(self, i, stop):
        j = self.line.find("`", i + 1, stop)
        if j < 0:
            return i + 1, False
        if _scan_region(self.line, i + 1, j):
            return j + 1, True
        return j + 1, False

    def _subst(self, i, stop):
        line = self.line
        j = min(_shell_sub_end(line, i + 2), stop)
        inner_end = j - 1 if line[j - 1:j] == ")" else j
        if _scan_region(line, i + 2, inner_end):
            return j, True
        return j, False

    def _double(self, i, stop):
        line = self.line
        i += 1
        content = []
        while i < stop:
            d = line[i]
            if d == "\\":
                if i + 1 < stop:
                    content.append(line[i + 1])
                i += 2
                continue
            if d == '"':
                i += 1
                break
            if d == "`":
                j = line.find("`", i + 1, stop)
                if j < 0:
                    i = stop
                else:
                    if _scan_region(line, i + 1, j):
                        return i, True
                    i = j + 1
                continue
            if line.startswith("$(", i):
                j = min(_shell_sub_end(line, i + 2), stop)
                inner_end = j - 1 if line[j - 1:j] == ")" else j
                if _scan_region(line, i + 2, inner_end):
                    return i, True
                i = j
                continue
            content.append(d)
            i += 1
        if self.cmd is None and content and self.accept("".join(content).strip(), i):
            return i, True
        return i, False

    def _word(self, i, stop):
        line = self.line
        start = i
        while i < stop and line[i] not in " \t\r\n;&|(){}<!\"'`":
            if line[i] == "\\":
                i += 2
                continue
            i += 1
        word = line[start:i]
        if not word:
            return i + 1, False
        return i, self.accept(word, i)

    def scan(self, start, stop):
        self.stop = stop
        i = start
        while i < stop:
            c = self.line[i]
            if c == "#":
                return False
            if c == "\\":
                i += 2
                continue
            if c == "'":
                i, hit = self._single(i, stop)
                if hit:
                    return True
                continue
            if c == '"':
                i, hit = self._double(i, stop)
                if hit:
                    return True
                continue
            if c == "`":
                i, hit = self._backtick(i, stop)
                if hit:
                    return True
                continue
            if self.line.startswith("$(", i):
                i, hit = self._subst(i, stop)
                if hit:
                    return True
                continue
            if c in ";&|(){}":
                self.cmd = self.wrapper = None
                self.skip_next = self.timeout_dur = False
                i += 1
                continue
            if c in " \t\r\n<>":
                i += 1
                continue
            i, hit = self._word(i, stop)
            if hit:
                return True
        return False


def _shell_has_sleep(line):
    return _ShellScan(line).scan(0, len(line))

def _strip_code(line, lang):
    out = []
    quote = None
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\" and i + 1 < len(line):
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if lang in ("py", "sh") and c == "#":
            break
        if lang == "rs" and line[i:i + 2] == "//":
            break
        if lang == "rs" and c == "'":
            m = re.match(r"'(?:\\.|[^'\\])'", line[i:])
            if m:
                i += m.end()
                continue
            out.append(c)
            i += 1
            continue
        if c == '"' or (lang != "rs" and c == "'"):
            quote = c
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _strip_lines(lines, lang):
    if lang == "rs":
        return CP["_rust_strip_lines"](lines)
    if lang != "py":
        return [_strip_code(line, lang) for line in lines]
    out, triple = [], None
    for line in lines:
        res, quote, i = [], None, 0
        while i < len(line):
            if triple:
                if line.startswith(triple, i):
                    triple, i = None, i + 3
                else:
                    i += 1
                continue
            c = line[i]
            if quote:
                if c == "\\" and i + 1 < len(line):
                    i += 2
                else:
                    if c == quote:
                        quote = None
                    i += 1
                continue
            if c == "#":
                break
            if line.startswith('"""', i) or line.startswith("'''", i):
                triple, i = line[i:i + 3], i + 3
                continue
            if c in ("'", '"'):
                quote, i = c, i + 1
                continue
            res.append(c)
            i += 1
        out.append("".join(res))
    return out

def _comment_text(line, lang):
    quote = None
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == "\\" and i + 1 < len(line):
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if lang in ("py", "sh") and c == "#":
            return line[i:]
        if lang == "rs" and line[i:i + 2] == "//":
            return line[i:]
        if c in ("'", '"') and not (lang == "rs" and c == "'" and not re.match(r"'(?:\\.|[^'\\])'", line[i:])):
            quote = c
        i += 1
    return ""


def _py_functions(src):
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return {}
    out = {}
    def walk(body, cls):
        for n in body:
            if isinstance(n, ast.ClassDef):
                walk(n.body, n.name)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start = min([n.lineno] + [d.lineno for d in n.decorator_list]) - 1
                out.setdefault((cls, n.name), []).append((start, n.end_lineno - 1, n.end_lineno - start))
                walk(n.body, cls)
    walk(tree.body, None)
    return out

def _rust_test_lines(lines):
    marks = set()
    stack = []
    pending = 0
    stripped = _strip_lines(lines, "rs")
    for i, raw in enumerate(lines):
        code = stripped[i]
        if "#[cfg(test)]" in code:
            pending += 1
        in_test = any(stack) or pending > 0
        for ch in code:
            if ch == "{":
                stack.append(pending > 0)
                pending = 0
            elif ch == "}" and stack:
                stack.pop()
        if pending and ";" in code and "{" not in code:
            pending = 0
        if any(stack) or in_test:
            marks.add(i)
    return marks


def _func_label(key):
    if isinstance(key, str):
        return key
    cls, name = key
    return f"{cls}.{name}" if cls else name

def _rust_angle_end(text):
    depth = 0
    for idx, ch in enumerate(text):
        if ch == "<":
            depth += 1
        elif ch == ">" and not (idx and text[idx - 1] in "-="):
            depth -= 1
            if depth == 0:
                return idx
    return -1


def _rust_type_name(rest):
    rest = rest.strip()
    while rest.startswith("<"):
        end = _rust_angle_end(rest)
        if end < 0:
            return ""
        rest = rest[end + 1:].lstrip()
    if " for " in rest:
        rest = rest.split(" for ", 1)[1].strip()
        while rest.startswith("<"):
            end = _rust_angle_end(rest)
            if end < 0:
                return ""
            rest = rest[end + 1:].lstrip()
    rest = rest.split(" where ")[0].strip()
    rest = re.sub(r"^(?:&\s*(?:(?:'|_)[A-Za-z_]\w*\s+(?=[\w(\[&*']))?(?:mut\s+)?)+", "", rest).strip()
    out, depth = [], 0
    for idx, ch in enumerate(rest):
        if ch == "<":
            depth += 1
            continue
        if ch == ">" and not (idx and rest[idx - 1] in "-="):
            if depth:
                depth -= 1
                continue
            break
        if depth:
            continue
        if ch in " {\t\r\n":
            break
        out.append(ch)
    name = "".join(out).strip("&'").strip(":")
    return name


def _outer_component(component):
    text = str(component or "").strip()
    m = re.match(r"(impl|trait|mod)\b\s*(.*)$", text)
    if not m:
        return None
    kind, rest = m.group(1), m.group(2).strip()
    if kind == "impl":
        return _rust_type_name(rest)
    mm = re.match(r"([A-Za-z_][A-Za-z0-9_]*)", rest)
    return mm.group(1) if mm else ""


def _rust_outer(scope):
    if isinstance(scope, (list, tuple)):
        for component in reversed(scope):
            found = _outer_component(component)
            if found is not None:
                return found
        return ""
    text = str(scope or "")
    matches = list(re.finditer(r"(?:^|::)(impl|trait|mod)\b", text))
    if not matches:
        return ""
    m = matches[-1]
    kind = m.group(1)
    rest = text[m.end():].strip()
    if kind == "impl":
        return _rust_type_name(rest)
    mm = re.match(r"([A-Za-z_][A-Za-z0-9_]*)", rest)
    return mm.group(1) if mm else ""

def _rust_funcs(lines):
    blocks = CP["_fn_blocks"](lines)
    mods = CP["_module_paths"](lines, True)
    out = {}
    for name, segs in blocks.items():
        for start, seg_lines, _t in segs:
            scope = mods[start][0] if start < len(mods) else ()
            outer = _rust_outer(scope)
            label = f"{outer}.{name}" if outer else name
            out.setdefault(label, []).append((start, len(seg_lines), seg_lines, scope))
    return out


def _load_baseline(raw):
    if raw is None:
        return {"files": {}, "functions": {}}
    try:
        obj = json.loads(raw)
    except ValueError as exc:
        raise RuntimeError(f"{BASELINE}: 读不懂：{exc}")
    if not isinstance(obj, dict):
        raise RuntimeError(f"{BASELINE}: 最外层要是对象")
    out = {}
    for sec in ("files", "functions"):
        val = obj.get(sec, {})
        if not isinstance(val, dict):
            raise RuntimeError(f"{BASELINE}: {sec} 要是对象")
        for key, num in val.items():
            if not isinstance(key, str) or isinstance(num, bool) or not isinstance(num, int) or num < 0:
                raise RuntimeError(f"{BASELINE}: {sec} 里的数要是非负整数")
        out[sec] = val
    return out


def _baseline_at(root, rev):
    if not rev:
        return {"files": {}, "functions": {}}, False
    raw = _show(root, rev, BASELINE)
    return _load_baseline(raw), raw is not None


def _baseline_grow_errors(old, new, old_present=None):
    errors = []
    has_old = bool(old["files"] or old["functions"]) if old_present is None else old_present
    for sec in ("files", "functions"):
        for key, val in new[sec].items():
            if key not in old[sec]:
                if has_old:
                    errors.append(f"{BASELINE}: 名单只许减，不许加：{sec} 多了 {key}")
            elif val > old[sec][key]:
                errors.append(f"{BASELINE}: 名单里的数只许减：{key} 从 {old[sec][key]} 改成了 {val}")
    return errors


def _dedent_text(lines):
    indents = [len(line) - len(line.lstrip(" \t")) for line in lines if line.strip()]
    cut = min(indents) if indents else 0
    return "\n".join(line[cut:] for line in lines)


def _rust_literals(text):
    out, i, n = [], 0, len(text)
    raw = re.compile(r'(?:b|c)?r(#*)"')
    char = re.compile(r"'(?:\\.|[^'\\])'")
    while i < n:
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            depth, j = 1, i + 2
            while j < n and depth:
                if text.startswith("/*", j):
                    depth += 1; j += 2
                elif text.startswith("*/", j):
                    depth -= 1; j += 2
                else:
                    j += 1
            i = j
            continue
        c = text[i]
        if c in "rbc" and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            m = raw.match(text, i)
            if m:
                close = '"' + m.group(1)
                end = text.find(close, m.end())
                end = n if end < 0 else end + len(close)
                out.append(text[i:end]); i = end; continue
        if c == '"' or (c in "bc" and i + 1 < n and text[i + 1] == '"'):
            j = i + (1 if c == '"' else 2)
            while j < n:
                if text[j] == "\\":
                    j += 2
                elif text[j] == '"':
                    j += 1
                    break
                else:
                    j += 1
            j = min(j, n)
            out.append(text[i:j]); i = j; continue
        if c == "'":
            m = char.match(text, i)
            if m:
                i = m.end(); continue
        i += 1
    return "\x00".join(out)


def _not_grown(news, olds, skip=()):
    """哪些过百行的新函数没变长。整条 impl 头一字不差才算同一个：只删没加、或七成像，老的又不比它短，就配得上；
    一个老的只用一次，有一种配法让大家都配上就行。剩下的，头变了但源码一字没改，也算没变长。"""
    fits, taken = {}, {}
    for i, (name, _s, length, body, scope, _src) in enumerate(news):
        if i in skip:
            continue
        for j, (old_name, _os, old_len, old_body, old_scope, _osrc) in enumerate(olds):
            if length <= 100 or length > old_len or (name, scope) != (old_name, old_scope):
                continue
            was, now = ("", "") if body is None else (_dedent_text(old_body), _dedent_text(body))
            left = iter(was.split("\n"))
            if (all(line in left for line in now.split("\n"))
                    or difflib.SequenceMatcher(None, was, now).ratio() >= 0.7):
                fits.setdefault(i, []).append(j)

    def place(i, seen):
        for j in fits[i]:
            if j not in seen:
                seen.add(j)
                if j not in taken or place(taken[j], seen):
                    taken[j] = i
                    return True
        return False
    for i in fits:
        place(i, set())
    for i, (name, _s, length, body, _scope, src) in enumerate(news):
        if i in skip:
            continue
        for j, old in enumerate(olds):
            if (length > 100 and body is not None and i not in taken.values() and j not in taken
                    and src == old[5] and name.rpartition(".")[2] == old[0].rpartition(".")[2]):
                taken[j] = i
    return set(taken.values())


def _listed_limit(allowed, path, name):
    outer, _dot, short = name.rpartition(".")
    names = {name, *(o + sep + short for o in (outer, outer.rpartition("::")[2]) for sep in (".", "::") if outer)}
    limits = [allowed[f"{path}::{n}"] for n in names if f"{path}::{n}" in allowed]
    return min(limits) if limits else None


def _rule_function_len(root, mb, head, files, baseline=None, old_present=True):
    errors = []
    allowed = (baseline or {}).get("functions", {})
    for path in files:
        if not path.endswith((".rs", ".py")):
            continue
        old = _show(root, mb, path)
        new = _show(root, head, path)
        if new is None:
            continue
        new_lines, kind = _source_lines(new), path.rsplit(".", 1)[1]
        mark = "// 长：" if kind == "rs" else "# 长："

        def funcs(text):
            if kind == "py":
                return [(_func_label(k), s, n, None, nth, "")
                        for k, v in _py_functions(text).items() for nth, (s, _e, n) in enumerate(v)]
            src = _source_lines(text)
            clean = [re.sub(r"^(\s*(?:pub(?:\([^)]*\))?\s+)?)extern\s+(?:\"[^\"]*\"\s+)?(fn\b)",
                            r"\1\2", x) for x in _strip_lines(src, "rs")]
            out = []
            for name, segs in _rust_funcs(clean).items():
                for start, length, seg_lines, scope in segs:
                    part = src[start:start + length]
                    out.append((name, start, length, seg_lines, scope,
                                _dedent_text(part) + "\x00" + _rust_literals("\n".join(part))))
            return out

        news = funcs(new)
        skip = {i for i, item in enumerate(news)
                if "长：" in _comment_text(new_lines[item[1] - 1] if item[1] > 0 else "", kind)}
        olds = funcs(old) if old is not None else []; same = _not_grown(news, olds, skip)
        ids = {(o[0], o[4]) for o in olds}
        for i, (name, start, length, _body, _scope, *_rest) in enumerate(news):
            comment = _comment_text(new_lines[start - 1] if start > 0 else "", kind)
            if "长：" in comment:
                reason = comment.split("长：", 1)[1].strip()
                print(f"跳过：{path}:{start + 1}: function too long（{length} 行，{mark}{reason}）")
                continue
            limit = _listed_limit(allowed, path, name)
            over = limit is not None and length > limit
            if limit is not None and not over and not old_present and (i in same or (name, _scope) in ids):
                continue
            if over or (length > 100 and i not in same):
                cap = f"，名单上限 {limit}" if over else ""
                errors.append(f"{path}:{start + 1}: function too long（{length} 行{cap}）："
                              f"拆小，或上一行写 {mark}<理由>")
    return errors


def _rule_file_len(root, mb, head, files, baseline=None, old_present=True):
    errors = []
    allowed = (baseline or {}).get("files", {})
    for path in files:
        old = _show(root, mb, path)
        new = _show(root, head, path)
        if new is None or not path.endswith((".rs", ".py", ".sh")):
            continue
        n = len(_source_lines(new))
        oldn = len(_source_lines(old)) if old is not None else 0
        if n > 1000:
            limit = allowed.get(path)
            if limit is not None and n > limit:
                errors.append(f"{path}:1001: file too long（{n} 行，名单上限 {limit}）：拆成小文件")
                continue
            if limit is not None and not old_present:
                continue
            if old is None or n > oldn or oldn <= 1000:
                errors.append(f"{path}:1001: file too long（{n} 行）：拆成小文件")
    return errors


def _rule_line_width(root, mb, head, files, removed):
    errors = []
    for path, added in files.items():
        if not path.endswith((".rs", ".py", ".sh")):
            continue
        for line_no, line in added:
            if len(line) <= 120:
                continue
            old = removed.get((path, line_no))
            if old is not None and len(old) > 120 and difflib.SequenceMatcher(None, old, line).ratio() >= 0.8:
                continue
            errors.append(f"{path}:{line_no}: line too long（{len(line)} 字符）："
                          f"折行到 120 字符以内")
    return errors


def _rule_crash(root, mb, head, files):
    errors = []
    pats = (("unwrap(", r"\bunwrap\s*\("), ("expect(", r"\bexpect\s*\("),
            ("panic!", r"\bpanic!\s*[\(\[\{]"), ("unreachable!", r"\bunreachable!\s*[\(\[\{]"))
    for path, added in files.items():
        if not path.startswith("crates/") or "/src/" not in path or "/src/testkit/" in path or not path.endswith(".rs"):
            continue
        new = _show(root, head, path) or ""
        lines = _source_lines(new)
        code_lines = _strip_lines(lines, "rs")
        test_lines = _rust_test_lines(lines)
        for line_no, line in added:
            idx = line_no - 1
            if idx in test_lines:
                continue
            code = code_lines[idx] if idx < len(code_lines) else _strip_code(line, "rs")
            hit = next((name for name, pat in pats if re.search(pat, code)), None)
            if not hit:
                continue
            prev = lines[idx - 1] if idx > 0 else ""
            if "走不到：" in _comment_text(prev, "rs"):
                continue
            errors.append(f"{path}:{line_no}: crash-prone `{hit}` in product code："
                          f"返回错误；真走不到就在上一行写 // 走不到：<为什么>")
    return errors


def _rule_dropped(root, mb, head, files):
    errors = []
    comments = {"rs": "//", "py": "#", "sh": "#"}
    for path, added in files.items():
        lang = ("rs" if path.endswith(".rs") else "py" if path.endswith(".py")
                else "sh" if path.endswith(".sh") else None)
        if not lang:
            continue
        new = _show(root, head, path) or ""
        lines = _source_lines(new)
        code_lines = _strip_lines(lines, lang)
        for line_no, line in added:
            code = code_lines[line_no - 1] if line_no - 1 < len(code_lines) else _strip_code(line, lang)
            bad = False
            if lang == "rs" and re.search(r"\blet\s+_\s*=", code):
                bad = True
            if lang == "py" and re.search(r"^\s*except\b.*:\s*pass\b", code):
                bad = True
            idx = line_no - 1
            raw = lines[idx] if idx < len(lines) else line
            prev = lines[idx - 1] if idx > 0 else ""
            prev_code = code_lines[idx - 1] if idx > 0 else ""
            if lang == "py" and code.strip() == "pass" and re.match(r"^\s*except\b.*:\s*$", prev_code):
                bad = True
            if lang == "py" and re.match(r"^\s*except\b.*:\s*$", code):
                nxt = lines[line_no] if line_no < len(lines) else ""
                if nxt.strip() == "pass":
                    bad = True
            if not bad:
                continue
            if _comment_text(raw, lang) or _comment_text(prev, lang):
                continue
            errors.append(f"{path}:{line_no}: dropped error without reason："
                          f"同一行或上一行写 {comments[lang]} <为什么可以丢>")
    return errors


def _rule_test_sleep(root, mb, head, files):
    errors = []
    for path, added in files.items():
        is_test = (re.search(r"(^|/)tests?/", path) or "/src/testkit/" in path
                   or pathlib.PurePosixPath(path).name.startswith("test_"))
        if not is_test:
            continue
        lang = ("rs" if path.endswith(".rs") else "py" if path.endswith(".py")
                else "sh" if path.endswith(".sh") else None)
        if not lang:
            continue
        lines = _source_lines(_show(root, head, path))
        code_lines = _strip_lines(lines, lang)
        for line_no, line in added:
            if lang == "sh":
                is_sleep = _shell_has_sleep(line)
            else:
                code = code_lines[line_no - 1] if line_no - 1 < len(code_lines) else _strip_code(line, lang)
                is_sleep = re.search(r"\bsleep\s*\(", code)
            if not is_sleep:
                continue
            prev = lines[line_no - 2] if line_no > 1 else ""
            if "等：" in _comment_text(prev, lang) or "等：" in _comment_text(line, lang):
                continue
            errors.append(f"{path}:{line_no}: sleep in test without reason：上一行写 // 等：<在等什么>")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root).resolve()
    try:
        mb, files, removed = _changed(root, a.base, a.head)
        old_base, old_present = _baseline_at(root, mb)
        raw_new = _show(root, a.head, BASELINE)
        errs = []
        if old_present and raw_new is None:
            errs.append(f"少了 {BASELINE}：不能删名单文件")
            new_base = old_base
        else:
            new_base = _load_baseline(raw_new)
        errs += _baseline_grow_errors(old_base, new_base, old_present)
        errs += _rule_function_len(root, mb, a.head, files, new_base, old_present)
        errs += _rule_file_len(root, mb, a.head, files, new_base, old_present)
        errs += _rule_line_width(root, mb, a.head, files, removed)
        errs += _rule_crash(root, mb, a.head, files)
        errs += _rule_dropped(root, mb, a.head, files)
        errs += _rule_test_sleep(root, mb, a.head, files)
    except Exception as exc:  # noqa: BLE001 - 自己没跑成统一退出 2
        print(f"check_code.py 没跑成：{exc}", file=sys.stderr)
        return 2
    for e in errs:
        print(e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
