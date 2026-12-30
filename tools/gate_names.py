"""Program/package name matching for gate checks (#490)."""
import pathlib
import re
import tomllib


def _repo_root(root):
    if root:
        return pathlib.Path(root).resolve()
    return pathlib.Path(__file__).resolve().parent.parent


def _package_names(path, root=None):
    base = _repo_root(root)
    rel = pathlib.Path(str(path).replace("\\", "/"))
    full = rel.resolve() if rel.is_absolute() else (base / rel).resolve()
    names = set()
    for parent in [full.parent, *full.parents]:
        cf = parent / "Cargo.toml"
        if not cf.is_file():
            continue
        try:
            with cf.open("rb") as f:
                data = tomllib.load(f)
            pkg = data.get("package") if isinstance(data, dict) else None
            nm = pkg.get("name") if isinstance(pkg, dict) else None
            if isinstance(nm, str) and nm.strip():
                names.add(nm.strip().lower())
        except (OSError, ValueError, tomllib.TOMLDecodeError):
            return set()
        break
    return names
def _prog_matches(prog, path, root=None):
    if not prog:
        return False
    pr = str(prog).replace("\\", "/").lower().lstrip("./")
    p = str(path).replace("\\", "/").lower().lstrip("./")
    base = p.rsplit("/", 1)[-1]
    stem = base.rsplit(".", 1)[0]
    if "/" in pr:
        return pr == p or pr.endswith("/" + p) or pr.endswith(" " + p)
    if "::" in pr:
        pkg_part, target = pr.split("::", 1)
        pkgs = _package_names(path, root)
        if pkgs:
            for pref in ("crates/", "tests/"):
                if p.startswith(pref):
                    pkgs.add(p.split("/", 1)[1].split("/", 1)[0])
        if pkg_part not in pkgs:
            return False
        targets = {stem}
        if "/tests/" in "/" + p:
            tail = ("/" + p).rsplit("/tests/", 1)[1]
            if "/" in tail:
                targets.add(tail.split("/", 1)[0])
        return target in targets or target.rsplit(".", 1)[0] in targets
    parts = pr.split(".")
    if len(parts) >= 4:
        dotted = "/".join(parts[:-2])
        cands = {dotted, dotted + ".py", dotted + ".rs"}
        return any(pr2 == p or p.endswith("/" + pr2) for pr2 in cands)
    if len(parts) in (2, 3) and all(parts):
        first = parts[0]
        short = {base, stem}
        for mark in ("/tests/", "tests/", "crates/"):
            if mark in "/" + p:
                tail = ("/" + p).rsplit(mark, 1)[1]
                short.add(tail)
                short.add(tail.rsplit("/", 1)[-1])
                short.add(tail.rsplit("/", 1)[-1].rsplit(".", 1)[0])
        if "/" in p:
            short.add(p.split("/tests/", 1)[-1])
        return first in short or first in {s.rsplit(".", 1)[0] for s in short}
    cands = {p, base, stem}
    for mark in ("/tests/", "tests/"):
        if mark in p:
            tail = p.split(mark, 1)[1]
            cands.add(tail)
            cands.add(tail.rsplit(".", 1)[0])
    cands.discard("")
    return any(pr == c for c in cands)
