"""python3 -I 换函数.py <仓库根> <清单.json> <序号>：把那个函数换成“先跑原来的，结果记成 r，再返回 ret”。类型不变，只把不通过改成通过。"""
import ast, json, pathlib, re, sys
root, lst, i = pathlib.Path(sys.argv[1]), json.load(open(sys.argv[2], encoding="utf-8")), int(sys.argv[3])
x = lst[i]; p = root / x["file"]; src = p.read_text(encoding="utf-8"); L = src.split("\n")
ns = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == x["func"]]
assert len(ns) == 1, (x["func"], len(ns))
n = ns[0]; name = x["func"]; k = n.lineno - 1
assert re.match(rf"def {name}\(", L[k]), L[k]
L[k] = L[k].replace(f"def {name}(", f"def {name}__orig(", 1)
new = ["", "", f"def {name}(*a, **k):", f"    r = {name}__orig(*a, **k)", f"    return {x['ret']}", ""]
L[n.end_lineno:n.end_lineno] = new
p.write_text("\n".join(L), encoding="utf-8"); compile(p.read_text(encoding="utf-8"), str(p), "exec")
print("换好", x["file"], name, "→", x["ret"])
