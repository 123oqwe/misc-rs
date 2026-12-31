"""Safe sandbox writes shared by Python/shell/Rust old-test checks (#512)."""
import pathlib


def _checked(root, rel):
    root = pathlib.Path(root)
    relp = pathlib.Path(rel)
    if relp.is_absolute() or ".." in relp.parts:
        raise RuntimeError(f"unsafe sandbox path: {rel}")
    base = root.resolve()
    cur = root
    for part in relp.parts:
        cur = cur / part
        if cur.is_symlink():
            raise RuntimeError(f"symlink in sandbox path: {rel}")
    dest = (root / relp).resolve(strict=False)
    if dest != base and base not in dest.parents:
        raise RuntimeError(f"path escapes sandbox: {rel}")
    return root / relp


def safe_read(root, rel, default=""):
    path = _checked(root, rel)
    if not path.is_file():
        return default
    return path.read_text(encoding="utf-8")


def safe_write(root, rel, text):
    path = _checked(root, rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
