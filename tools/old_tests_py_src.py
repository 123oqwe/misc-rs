"""Read-only Python source helpers for tools/old_tests.py (#512)."""
import ast
import re


def _node_key(node):
    return type(node).__name__ + ":" + ast.dump(node, include_attributes=False)


def _is_assert_call(node):
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute):
        return func.attr.startswith("assert")
    if isinstance(func, ast.Name):
        return func.id.startswith("assert")
    return False


def _assert_nodes(node):
    out = []
    for item in ast.walk(node):
        if isinstance(item, ast.Assert) or _is_assert_call(item):
            out.append(item)
    out.sort(key=lambda n: (getattr(n, "lineno", 0), getattr(n, "col_offset", 0)))
    return out


def _py_test_map(text):
    tree = ast.parse(text)
    raw, errors = {}, []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        if node.name in raw:
            errors.append(f"duplicate class {node.name}")
        methods, blocked, bases = {}, set(), []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(base.attr)
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test"):
                if item.name in methods:
                    errors.append(f"duplicate test {node.name}.{item.name}")
                methods[item.name] = item
            elif isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name) and target.id.startswith("test"):
                        blocked.add(target.id)
            elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                if item.target.id.startswith("test"):
                    blocked.add(item.target.id)
        for name in blocked:
            methods.pop(name, None)
        raw[node.name] = (bases, methods, blocked)

    def resolve(cname, seen):
        if cname not in raw or cname in seen:
            return {}
        bases, methods, blocked = raw[cname]
        out = {}
        for base in bases:
            out.update(resolve(base, seen | {cname}))
        for name in blocked:
            out.pop(name, None)
        out.update(methods)
        return out

    tests = {}
    for cname in raw:
        for mname, node in resolve(cname, set()).items():
            tests[f"{cname}.{mname}"] = node
    return tests, errors
def _script_assertions(text):
    tree = ast.parse(text)
    return _assert_nodes(tree)


def _py_body_statements(node):
    return [item for item in node.body
            if not (isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant)
                    and isinstance(item.value.value, str))]


def _py_candidates(base_text, head_text, test_name):
    if test_name == "__main__":
        base_tree, head_tree = ast.parse(base_text), ast.parse(head_text)
        base_nodes = _assert_nodes(base_tree)
        head_nodes = _assert_nodes(head_tree)
        style = "assert"
        if not base_nodes:
            style = "fail"
            base_nodes = _py_body_statements(base_tree)
            head_nodes = _py_body_statements(head_tree)
    else:
        base_tests, base_errors = _py_test_map(base_text)
        if base_errors:
            return [], "; ".join(base_errors)
        head_tests, head_errors = _py_test_map(head_text)
        if head_errors:
            return [], "; ".join(head_errors)
        base_test = base_tests.get(test_name)
        head_test = head_tests.get(test_name)
        if base_test is None:
            return [], f"old test {test_name} not found in base file"
        if head_test is None:
            return [], f"old test {test_name} is missing from PR version"
        base_nodes = _assert_nodes(base_test)
        if base_nodes:
            style = "assert"
            head_nodes = _assert_nodes(head_test)
        else:
            style = "fail"
            base_nodes = _py_body_statements(base_test)
            head_nodes = _py_body_statements(head_test)
    if not base_nodes:
        return [], f"old test {test_name} has no old assertion or statement to plant before"
    located = []
    lenient = style == "fail" and bool(_py_helper_assertions(base_text))
    def call_sig(node):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            return _node_key(node.value.func)
        return None
    for base_node in base_nodes:
        key = _node_key(base_node)
        match = next((n for n in head_nodes if _node_key(n) == key), None)
        if match is None and lenient and call_sig(base_node):
            match = next((n for n in head_nodes if call_sig(n) == call_sig(base_node)), None)
        if match is None:
            return [], (f"old test {test_name}: old assertion/statement removed or moved: "
                        f"line {base_node.lineno}")
        located.append((base_node, match, style))
    return located, None


def _py_bomb_line(node, line, style):
    indent = line[:len(line) - len(line.lstrip())]
    if style == "fail":
        return indent + 'self.fail("canary")\n'
    if isinstance(node, ast.Assert):
        return indent + "assert 1 == 2\n"
    return indent + "self.assertEqual(1, 2)\n"


def _py_insert_bombs(head_text, targets):
    lines = head_text.splitlines(True)
    seen = set()
    for line_no, node, style in sorted(targets, key=lambda x: (x[0], -getattr(x[1], "col_offset", 0)),
                                       reverse=True):
        key = (line_no, getattr(node, "col_offset", 0))
        if key in seen:
            continue
        seen.add(key)
        idx = max(0, min(len(lines), line_no - 1))
        source = lines[idx] if idx < len(lines) else ""
        base_indent = source[:len(source) - len(source.lstrip())]
        before = source[:node.col_offset]
        if node.col_offset > len(base_indent) and before.rstrip().endswith(":"):
            body_indent = base_indent + "    "
            after = source[node.col_offset:].rstrip("\r\n")
            ending = "\n" if source.endswith("\n") else ""
            bomb = _py_bomb_line(node, source, style).strip()
            lines[idx] = before.rstrip() + "\n" + body_indent + bomb + "\n" + body_indent + after + ending
        else:
            lines.insert(idx, _py_bomb_line(node, source, style))
    return "".join(lines)


def _py_helper_assertions(text):
    tree = ast.parse(text)
    seen, out = set(), []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name.startswith("test"):
            continue
        for item in _assert_nodes(node):
            if id(item) not in seen:
                seen.add(id(item))
                out.append(item)
    out.sort(key=lambda n: (n.lineno, n.col_offset))
    return out


def _py_helper_defs(text):
    tree = ast.parse(text)
    out = []

    def visit(node, scope):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                visit(child, scope + (child.name,))
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not child.name.startswith("test"):
                    out.append({"name": child.name, "scope": scope,
                                "body": ast.dump(child, include_attributes=False),
                                "has_assert": bool(_assert_nodes(child))})
                visit(child, scope)
            else:
                visit(child, scope)

    visit(tree, ())
    return out


def _py_helpers_unchanged(base_text, head_text):
    old = _py_helper_defs(base_text)
    old_helpers = [d for d in old if d["has_assert"]]
    if not old_helpers:
        return None
    names = {d["name"] for d in old_helpers}
    head = _py_helper_defs(head_text)

    def rel(defs):
        return sorted((d["scope"], d["name"], d["body"])
                      for d in defs if d["name"] in names)

    return rel(old) == rel(head)


def _py_helper_bombs(base_text, head_text):
    old = _py_helper_assertions(base_text)
    if not old:
        return None, None
    head = _py_helper_assertions(head_text)
    matched, cursor = [], 0
    for node in old:
        key = _node_key(node)
        for idx in range(cursor, len(head)):
            if _node_key(head[idx]) == key:
                matched.append(head[idx])
                cursor = idx + 1
                break
    old_mod = _py_insert_bombs(base_text, [(n.lineno, n, "assert") for n in old])
    head_mod = _py_insert_bombs(head_text, [(n.lineno, n, "assert") for n in matched])
    return old_mod, head_mod
