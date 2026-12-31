#!/usr/bin/env python3
"""check_paths.py 看字面，会误拦几种没害处的改动（#503）。它原来的判断一个字不改：它说有事，就把改前、改后都化成
意思一样的最简写法，让它自己再判一次，它自己说没事了才放。这里只做跑测试时意思不变的改写，看不懂的原样留着，照旧拦。"""
import collections
import re

TOKEN = re.compile(r'\s+|r(#*)".*?"\1|"(?:\\.|[^"\\])*"|(?:r#)?\w+(?:\s*::\s*\w+)*|[(),=]', re.S)
NAMED = re.compile(r"\b(?:fn|mod)\s+(?:r#)?\w+")
ITEM = re.compile(r"\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:(?:async|unsafe|const(?=\s+(?:unsafe\s+)?fn))\s+)*"
                  r"(fn|mod|const|static|struct|enum|type|trait|union)\s+(?:mut\s+)?(?:r#)?(\w+)")
RISKY = re.compile(r"macro|\bimpl\b|#!|no_mangle|export_name|\blink|\bextern\b|\binclude|\bpath\b|\bstatic\b")


def _tokens(text):
    out, at = [], 0
    while at < len(text):
        m = TOKEN.match(text, at)
        if not m:
            return None
        out += [m[0]] if m[0].strip() else []
        at = m.end()
    return out


def _split(toks):
    """顶层逗号切开，末尾多一个逗号不算；括号不配对就是看不懂。"""
    out, cur, depth = [], [], 0
    for t in toks:
        depth += (t == "(") - (t == ")")
        if depth < 0:
            return None
        if t == "," and not depth:
            out.append(cur)
            cur = []
        else:
            cur.append(t)
    out += [cur] if cur else []
    return None if depth or not all(out) else out


def _args(toks, *names):
    """`名字(…)` 括号里的几段；不是这个样子就是 None。"""
    if len(toks) < 3 or toks[0] not in names or toks[1] != "(" or toks[-1] != ")":
        return None
    return _split(toks[2:-1])


def _pred(toks, testing):
    """条件化简：一定成立是 True，一定不成立是 False，别的是化简后的那串。`cfg_attr` 里的 test 跑测试时一定成立。"""
    if testing and toks == ["test"]:
        return True
    parts = _args(toks, "all", "any", "not")
    if parts is None:
        return toks
    kids = [_pred(p, testing) for p in parts]
    if toks[0] == "not":
        if len(kids) != 1:
            return toks
        return (not kids[0]) if isinstance(kids[0], bool) else ["not", "(", *kids[0], ")"]
    stop = toks[0] == "any"  # any 碰到 True 就是 True，all 碰到 False 就是 False
    if any(k is stop for k in kids):
        return stop
    kids = [k for k in kids if not isinstance(k, bool)]
    if len(kids) < 2:
        return kids[0] if kids else not stop
    return [toks[0], "(", *[t for i, k in enumerate(kids) for t in ([","] if i else []) + k], ")"]


def _expand(toks):
    """一条属性化成最简的几条。`cfg_attr` 的条件一定成立，里面的就摊开；说不准的仍是一条，里面有几个还是几个，
    让 check_paths.py 照原来的规矩判。"""
    parts = _args(toks, "cfg_attr")
    if parts and len(parts) > 1:
        when = _pred(parts[0], True)
        if when is False:  # 永远不成立：原样留着，让 check_paths.py 自己拦
            return [toks]
        inside = [e for p in parts[1:] for e in _expand(p) if e[0] != "allow"]  # allow 只管编译警告，跑测试时没有用
        if when is True or not inside:
            return inside
        return [["cfg_attr", "(", *when, *[t for e in inside for t in (",", *e)], ")"]]
    parts = _args(toks, "cfg")
    if parts and len(parts) == 1:
        when = _pred(parts[0], False)
        return [] if when is True else [["cfg", "(", *(when or ["any", "(", ")"]), ")"]]
    return [toks]


def _spans(lines, tools):
    """哪几行是属性。先抹掉字符串和注释再找：多行字符串里长得像属性的行不算；文字还取原来的。"""
    found = tools["_attr_spans"](tools["_rust_strip_lines"](lines))
    return {n: (s, "\n".join(lines[s:e + 1]), e) for n, (s, _body, e) in found.items()}


def _macro_lines(clean):
    text, skip, i = "\n".join(clean), set(), 0
    while True:
        m = re.search(r"[A-Za-z_][A-Za-z0-9_]*!", text[i:])
        if not m:
            return skip
        start = i + m.start()
        j = i + m.end()
        while j < len(text) and text[j].isspace():
            j += 1
        if j >= len(text) or text[j] not in "([{":
            i = j
            continue
        depth, k = 0, j
        while k < len(text):
            if text[k] in "([{":
                depth += 1
            elif text[k] in ")]}":
                depth -= 1
                if depth == 0:
                    k += 1
                    break
            k += 1
        skip.update(range(text.count("\n", 0, start), text.count("\n", 0, k - 1) + 1))
        i = k


def plain_attrs(text, tools):
    """整行都是属性的 `cfg`、`cfg_attr` 换成最简写法；带注释的、看不懂的不动。`#!` 和 `#` 分开，不混。"""
    lines = text.splitlines()
    spans = {s: (body, e) for s, body, e in _spans(lines, tools).values()}
    skip = _macro_lines(tools["_rust_strip_lines"](lines))
    out, n = [], 0
    while n < len(lines):
        if n in skip:
            out.append(lines[n])
            n += 1
            continue
        body, end = spans.get(n, ("", n))
        raw = "\n".join(lines[n:end + 1])
        m = re.fullmatch(r"(\s*)(#!?)\s*\[\s*(cfg(?:_attr)?\b.*)\]\s*", raw, re.S)
        toks = _tokens(m[3]) if m and body else None
        if toks and _split(toks) and len(_split(toks)) == 1:
            out += [f"{m[1]}{m[2]}[{_join(t)}]" for t in _expand(toks)]
        else:
            out += lines[n:end + 1]
        n = max(end, n) + 1
    return "\n".join(out) + "\n"


def _join(toks):
    out = ""
    for t in toks:
        out += ", " if t == "," else " = " if t == "=" else t
    return out


def _items(text, tools):
    """每个函数、模块、常量，还有别的头上带属性的行：(哪一类, 名字或者那行字, 头上的属性和外层的 cfg, 在哪层模块里)。
    一行里有 fn、mod 却没认全的，返回 None：看不懂就不放。"""
    lines, out = text.splitlines(), []
    code, spans = tools["_rust_strip_lines"](lines), _spans(lines, tools)
    mods = tools["_module_paths"]([x if n in spans else code[n] for n, x in enumerate(lines)])
    for n, line in enumerate(code):
        m, attrs, up = ITEM.match(line), [], n - 1
        if len(NAMED.findall(line)) != bool(n not in spans and m and m[1] in ("fn", "mod")):
            return None
        if n in spans or not line.strip():
            continue
        while up >= 0 and (up in spans or not code[up].strip()):
            attrs, up = ([spans[up][1], *attrs], spans[up][0] - 1) if up in spans else (attrs, up - 1)
        if m or attrs:
            above = tuple(re.sub(r"\s+", " ", x.strip()) for x in attrs) + tuple(mods[n][1])
            out.append((m[1] if m else "", m[2] if m else " ".join(line.split()), above, mods[n][0]))
    return out


def _kept(before, after, tools):
    """老的每个函数、模块，连同头上的属性，化简以后都原样还在（搬了地方也算）。
    check_paths.py 按行比，属性从这个头上挪到那个头上它看不出来，所以这里另查一遍。"""
    old, new = _items(before, tools), _items(after, tools)
    if old is None or new is None:
        return False
    return not collections.Counter(x[:3] for x in old) - collections.Counter(x[:3] for x in new)


def _unrelated(before, mod, rest, tools):
    """这个新模块和老的分得清：没有和老测试、老常量同名的；同名的只能是帮手函数，而且去掉它以后，
    剩下的那个帮手和一条老测试在同一层，说得清老测试跟的是哪个。"""
    is_test = lambda x: x[0] == "fn" and any(re.search(r"\btest\b", a) for a in x[2])
    old, new, left = (_items(text, tools) for text in (before, mod, rest))
    if None in (old, new, left):
        return False
    names, tests = {x[1] for x in old}, {x[1] for x in old if is_test(x)}
    homes = {x[3] for x in left if is_test(x) and x[1] in tests}
    return all(x[0] == "fn" and not is_test(x) and x[1] not in tests
               and all(y[3] in homes for y in left if y[:2] == x[:2]) for x in new if x[1] in names)


def without_new_mod(before, after, tools):
    """新加的、和别处不相干的顶层模块，一次去掉一个：给出（去掉以后的，模块自己）。"""
    lines, code = after.splitlines(), tools["_rust_strip_lines"](after.splitlines())
    for n, line in enumerate(code):
        m = re.match(r"mod\s+(\w+)\s*\{", line)
        if not m or re.search(rf"\b{m[1]}\b", before) or n and lines[n - 1].lstrip().startswith(("#", "//", "/*")):
            continue
        depth, end = 0, n
        for end in range(n, len(code)):
            depth += code[end].count("{") - code[end].count("}")
            if depth <= 0:
                break
        body, rest = "\n".join(lines[n:end + 1]), "\n".join(lines[:n] + lines[end + 1:]) + "\n"
        if depth == 0 and code[end].strip() == "}" and not RISKY.search(body) and not re.search(rf"\b{m[1]}\b", rest):
            yield rest, body + "\n"


def recheck(judge, issues, before, after, rest, tools):
    """judge 是 check_paths.py 原来的判断，rest 是它别的参数（第 3 个是 pythonish，第 5 个是路径）。"""
    if rest[3]:
        return issues
    if rest[2] or not rest[4].endswith(".rs"):
        return issues
    b, a = plain_attrs(before, tools), plain_attrs(after, tools)
    if _kept(b, a, tools) and not judge(b, a, *rest):
        return []
    fine = any(_kept(b, left, tools) and _unrelated(b, mod, left, tools)
               and not judge(b, left, *rest) and not judge(b, b + mod, *rest)
               for left, mod in without_new_mod(b, a, tools))
    return [] if fine else issues
