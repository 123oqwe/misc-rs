#!/usr/bin/env python3
"""check_paths.py 看字面，会误拦几种没害处的改动（#503）。它原来的判断一个字不改：它说有事，就把改前、改后都化成
意思一样的最简写法，让它自己再判一次，它自己说没事了才放。这里只做跑测试时意思不变的改写，看不懂的原样留着，照旧拦。"""
import ast
import collections
import re
import unittest

TOKEN = re.compile(r'\s+|r(#*)".*?"\1|"(?:\\.|[^"\\])*"|(?:r#)?\w+(?:\s*::\s*\w+)*|[(),=]', re.S)
ITEM = re.compile(r"\s*(?:pub(?:\([^)]*\))?\s+)?(?:(?:async|unsafe|const(?=\s+(?:unsafe\s+)?fn))\s+)*"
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


def plain_attrs(text, tools):
    """整行都是属性的 `cfg`、`cfg_attr` 换成最简写法；带注释的、看不懂的不动。`#!` 和 `#` 分开，不混。"""
    lines = text.splitlines()
    spans = {s: (body, e) for s, body, e in tools["_attr_spans"](lines).values()}
    out, n = [], 0
    while n < len(lines):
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
    """每个函数、模块、常量这类有名字的：(哪一类, 名字, 头上的属性, 在哪层模块里)。"""
    lines, out = text.splitlines(), []
    spans, mods = tools["_attr_spans"](lines), tools["_module_paths"](lines)
    for n, line in enumerate(tools["_rust_strip_lines"](lines)):
        m, attrs, up = ITEM.match(line), [], n - 1
        while m and up >= 0 and (up in spans or not lines[up].strip() or lines[up].lstrip().startswith("//")):
            attrs, up = ([spans[up][1], *attrs], spans[up][0] - 1) if up in spans else (attrs, up - 1)
        if m:
            cfgs = tuple(mods[n][1]) if n < len(mods) else ()
            out.append((m[1], m[2], tuple(re.sub(r"\s+", " ", x.strip()) for x in attrs) + cfgs,
                        mods[n][0]))
    return out


def _kept(before, after, tools):
    """老的每个函数、模块，连同头上的属性，化简以后都原样还在（搬了地方也算）。
    check_paths.py 按行比，属性从这个头上挪到那个头上它看不出来，所以这里另查一遍。"""
    old, new = (collections.Counter(x[:3] for x in _items(text, tools)) for text in (before, after))
    return not old - new


def _unrelated(before, mod, rest, tools):
    """这个新模块和老的分得清：没有和老测试、老常量同名的；同名的只能是帮手函数，而且去掉它以后，
    剩下的那个帮手和一条老测试在同一层，说得清老测试跟的是哪个。"""
    is_test = lambda x: x[0] == "fn" and any(re.search(r"\btest\b", a) for a in x[2])
    old, new, left = (_items(text, tools) for text in (before, mod, rest))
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


def moved_class(before, after):
    """Python：老类的内容一字不差搬进一个新类，老类空了。父类、装饰器也一样，两个名字别处都没提到，就把新类当成老类。"""
    try:
        old, new = ast.parse(before), ast.parse(after)
    except (SyntaxError, ValueError):
        return
    top = lambda tree: {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    head = lambda n: [ast.dump(x) for x in n.bases + n.keywords + n.decorator_list]
    same = lambda x, y: head(x) == head(y) and [*map(ast.dump, x.body)] == [*map(ast.dump, y.body)]
    once = lambda name, text: len(re.findall(rf"\b{name}\b", text)) == 1
    was, now = top(old), top(new)
    for a, node in was.items():
        left = now.get(a)
        if not once(a, before) or left and (not once(a, after) or [type(x) for x in left.body] != [ast.Pass]):
            continue
        if not left and re.search(rf"\b{a}\b", after):
            continue
        for c, to in now.items():
            if (not re.search(rf"\b{c}\b", before) and once(c, after) and same(to, node)
                    and a.startswith("Test") == c.startswith("Test")):
                text = re.sub(rf"\bclass {a}\b", "class Emptied_" + a, after)
                yield before, re.sub(rf"\bclass {c}\b", "class " + a, text)


def _binds(tree, name):
    """有几处给这个名字换了指向：赋值、参数、引入、`as`、定义，都算。只是读它不算。"""
    said = lambda v: v == name or isinstance(v, list) and name in [x for x in v if isinstance(x, str)]
    return sum(any(said(v) for v in vars(n).values()) for n in ast.walk(tree)
               if not isinstance(n, ast.Constant) and not (isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)))


def own_attrs(tree, before, hook):
    """测试方法给自己这个实例加新属性的 `setattr(self, 'x', …)` 在哪几处：self 没换过指向，
    'x' 在老文件里没出现过，也不是测试框架的名字。check_tdd.py 用。"""
    old, out = set(re.findall(r"\w+", before)), set()
    real = [n for n in tree.body if isinstance(n, ast.Import) and ast.unparse(n) == "import unittest"]
    bases = (["unittest.TestCase"], []) if len(real) == _binds(tree, "unittest") else ([],)
    # 父类只认真的 unittest.TestCase，或者没有父类：别处来的父类里，'x' 可能是动公共东西的 setter
    plain = [c for c in ast.walk(tree) if isinstance(c, ast.ClassDef) and [ast.unparse(b) for b in c.bases] in bases
             and not c.keywords and not c.decorator_list]
    methods = [f for c in plain for f in c.body if isinstance(f, ast.FunctionDef)]
    for fn in methods if not _binds(tree, "setattr") else ():
        reads = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
        if (fn.decorator_list or [a.arg for a in fn.args.args[:1]] != ["self"] or _binds(fn, "self") != 1
                or reads & {"exec", "eval"}):
            continue
        for call in ast.walk(fn):
            if (not isinstance(call, ast.Call) or ast.unparse(call.func) != "setattr"
                    or len(call.args) != 3 or call.keywords):
                continue
            who, what = call.args[:2]
            word = what.value if isinstance(what, ast.Constant) and isinstance(what.value, str) else ""
            if (ast.unparse(who) == "self" and re.fullmatch(r"[a-z]\w*", word) and word not in old
                    and not hook.match(word) and not word.startswith("test") and not hasattr(unittest.TestCase, word)):
                out.add((call.lineno, call.col_offset))
    return out


def new_helper(after, name):
    """模块顶上新加的帮手，定义的时候什么都不会做：没有装饰器，默认值都是写死的，类型标注里没有调用。check_tdd.py 用。"""
    tree = ast.parse(after)
    found = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    if len(found) != 1 or _binds(tree, name) != 1 or not re.match(r"assert|fail", name):
        return False
    fn, args = found[0], found[0].args
    values = [d for d in args.defaults + args.kw_defaults if d is not None]
    notes = [a.annotation for a in ast.walk(args) if isinstance(a, ast.arg)] + [fn.returns]
    doing = (ast.Call, ast.NamedExpr, ast.Lambda, ast.comprehension)
    return (not fn.decorator_list and all(isinstance(v, ast.Constant) for v in values)
            and not any(isinstance(x, doing) for n in notes if n for x in ast.walk(n)))


def recheck(judge, issues, before, after, rest, tools):
    """judge 是 check_paths.py 原来的判断，rest 是它别的参数（第 3 个是 pythonish，第 5 个是路径）。"""
    if rest[2] or rest[4].endswith(".py"):
        return [] if any(not judge(b, a, *rest) for b, a in moved_class(before, after)) else issues
    if not rest[4].endswith(".rs"):
        return issues
    b, a = plain_attrs(before, tools), plain_attrs(after, tools)
    if _kept(b, a, tools) and not judge(b, a, *rest):
        return []
    fine = any(_kept(b, left, tools) and _unrelated(b, mod, left, tools)
               and not judge(b, left, *rest) and not judge(b, b + mod, *rest)
               for left, mod in without_new_mod(b, a, tools))
    return [] if fine else issues
