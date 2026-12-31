"""Guard Cargo.toml / nextest.toml changes that disable old tests (#524)."""
import ast
import tomllib


def _load(raw):
    try:
        return tomllib.loads(raw.decode("utf-8", "replace"))
    except (tomllib.TOMLDecodeError, ValueError, TypeError):
        return None


def _false_paths(doc, keys):
    out = {}

    def walk(value, path):
        if isinstance(value, dict):
            for key, val in value.items():
                here = path + (key,)
                if key in keys and val is False:
                    out[here] = True
                walk(val, here)
        elif isinstance(value, list):
            for idx, val in enumerate(value):
                comp = idx
                if isinstance(val, dict):
                    if isinstance(val.get("name"), str):
                        comp = ("name", val["name"])
                    elif isinstance(val.get("path"), str):
                        comp = ("path", val["path"])
                walk(val, path + (comp,))
    walk(doc, ())
    return out


def _watch_paths(doc, keys):
    out = {}

    def walk(value, path):
        if isinstance(value, dict):
            for key, val in value.items():
                here = path + (key,)
                if key in keys:
                    out[here] = val
                walk(val, here)
        elif isinstance(value, list):
            for idx, val in enumerate(value):
                walk(val, path + (idx,))
    walk(doc, ())
    return out


def _required_features(doc):
    out = {}

    def walk(value, path):
        if isinstance(value, dict):
            if "required-features" in value:
                val = value["required-features"]
                out[path] = {x for x in val if isinstance(x, str)} if isinstance(val, list) else set()
            for key, val in value.items():
                if key != "required-features":
                    walk(val, path + (key,))
        elif isinstance(value, list):
            for idx, val in enumerate(value):
                component = idx
                if isinstance(val, dict):
                    if isinstance(val.get("name"), str):
                        component = ("name", val["name"])
                    elif isinstance(val.get("path"), str):
                        component = ("path", val["path"])
                walk(val, path + (component,))
    walk(doc, ())
    return out


def _fmt_path(path):
    return ".".join(str(x) for x in path)


def _cargo_errors(old, new):
    errors = []
    for path in sorted(set(_false_paths(new, {"autotests", "test"})) -
                       set(_false_paths(old, {"autotests", "test"})), key=str):
        errors.append(_fmt_path(path) + " = false")
    old_rf, new_rf = _required_features(old), _required_features(new)
    for path, feats in new_rf.items():
        extra = sorted(feats - old_rf.get(path, set()) - {"testkit"})
        if extra:
            errors.append(f"required-features added: {', '.join(extra)} at {_fmt_path(path)}")
    old_tests = old.get("test") if isinstance(old.get("test"), list) else []
    new_tests = [x for x in (new.get("test") or []) if isinstance(x, dict)] \
        if isinstance(new.get("test"), list) else []
    matched = set()
    for old_t in old_tests:
        if not isinstance(old_t, dict):
            continue
        label = old_t.get("name") or old_t.get("path") or "[[test]]"
        match = None
        if old_t.get("name") is not None:
            match = next((x for x in new_tests if x.get("name") == old_t.get("name")), None)
        elif old_t.get("path") is not None:
            hits = [x for x in new_tests if x.get("path") == old_t.get("path")]
            match = hits[0] if len(hits) == 1 else None
        if match is None:
            errors.append(f"old [[test]] {label} removed")
            continue
        matched.add(id(match))
        if old_t.get("path") != match.get("path"):
            errors.append(f"[[test]] {label} path changed")
        if match.get("harness") is False and old_t.get("harness") is not False:
            errors.append(f"[[test]] {label} harness = false")
    for new_t in new_tests:
        if id(new_t) not in matched and new_t.get("harness") is False:
            label = new_t.get("name") or new_t.get("path") or "[[test]]"
            errors.append(f"[[test]] {label} harness = false")
    return errors


def _nextest_errors(old, new):
    keys = {"default-filter", "filterset", "retries"}
    oldw, neww = _watch_paths(old, keys), _watch_paths(new, keys)
    errors = []
    for path in sorted(neww, key=str):
        if path not in oldw:
            errors.append("nextest " + ".".join(str(x) for x in path) + " appeared")
        elif oldw[path] != neww[path]:
            errors.append("nextest " + ".".join(str(x) for x in path) + " changed")
    for path in sorted(oldw, key=str):
        if path not in neww:
            errors.append("nextest " + ".".join(str(x) for x in path) + " removed")
    return errors


def disabled_config(before_b, after_b, path):
    old, new = _load(before_b), _load(after_b)
    if old is None or new is None or not isinstance(old, dict) or not isinstance(new, dict):
        return ["unreadable TOML"]
    if path.endswith("Cargo.toml"):
        return _cargo_errors(old, new)
    if path == ".config/nextest.toml":
        return _nextest_errors(old, new)
    return []


def py_assert_helper_last(before, after):
    try:
        old_tree, new_tree = ast.parse(before), ast.parse(after)
    except (SyntaxError, ValueError):
        return []
    def funcs(tree):
        out = []
        def walk(body, scope):
            for n in body:
                if isinstance(n, ast.ClassDef):
                    walk(n.body, scope + (n.name,))
                elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    key = scope + (n.name,)
                    out.append((key, n))
                    walk(n.body, key)
        walk(tree.body, ())
        return out
    is_assert = lambda n: isinstance(n, ast.Assert) or (
        isinstance(n, ast.Call) and "assert" in ast.unparse(n.func))
    old_helpers = {key for key, n in funcs(old_tree)
                   if not n.name.startswith("test_") and any(is_assert(x) for x in ast.walk(n))}
    ranges = []
    for key, n in funcs(new_tree):
        if key in old_helpers:
            last = max((x.lineno for x in ast.walk(n) if is_assert(x)), default=0)
            if last:
                ranges.append((n.lineno, last))
    return ranges
