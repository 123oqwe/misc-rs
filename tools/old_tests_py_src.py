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

    def linear(name, path=frozenset()):
        if name not in raw or name in path:
            return []
        bases = raw[name][0]
        seqs = [linear(b, path | {name}) for b in bases]
        seqs.append([b for b in bases if b in raw])
        out = [name]
        while any(seqs):
            pick = next((s[0] for s in seqs if s and not any(
                s[0] in t[1:] for t in seqs if t)), None)
            if pick is None:
                for s in seqs:
                    for item in s:
                        if item not in out:
                            out.append(item)
                break
            out.append(pick)
            for s in seqs:
                if s and s[0] == pick:
                    s.pop(0)
        return out

    tests = {}
    for cname in raw:
        methods = {}
        for cls in reversed(linear(cname)):
            if cls not in raw:
                continue
            _bases, own, blocked = raw[cls]
            methods.update(own)
            for name in blocked:
                methods.pop(name, None)
        for mname, node in methods.items():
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
    for base_node in base_nodes:
        key = _node_key(base_node)
        match = next((n for n in head_nodes if _node_key(n) == key), None)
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
    try:
        tree = ast.parse(head_text)
        parents, nodes = {}, {}
        for parent in ast.walk(tree):
            for child in ast.iter_child_nodes(parent):
                parents[child] = parent
            if hasattr(parent, "lineno"):
                nodes.setdefault((type(parent).__name__, parent.lineno,
                                  getattr(parent, "col_offset", 0)), parent)
    except SyntaxError:
        parents, nodes = {}, {}

    def stmt_line(node):
        cur = nodes.get((type(node).__name__, getattr(node, "lineno", 0),
                         getattr(node, "col_offset", 0)))
        while cur is not None:
            if isinstance(cur, ast.stmt):
                return cur.lineno
            cur = parents.get(cur)
        return node.lineno

    seen = set()
    for line_no, node, style in sorted(targets, key=lambda x: (x[0], -getattr(x[1], "col_offset", 0)),
                                       reverse=True):
        target_line = stmt_line(node)
        key = (target_line, getattr(node, "col_offset", 0) if target_line == line_no else 0)
        if key in seen:
            continue
        seen.add(key)
        idx = max(0, min(len(lines), target_line - 1))
        source = lines[idx] if idx < len(lines) else ""
        base_indent = source[:len(source) - len(source.lstrip())]
        if target_line != line_no:
            lines.insert(idx, _py_bomb_line(node, source, style))
            continue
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
