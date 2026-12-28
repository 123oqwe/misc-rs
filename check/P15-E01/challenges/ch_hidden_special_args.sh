TARGET=$(cargo metadata --format-version=1 --no-deps | python3 -c 'import json,sys; print(json.load(sys.stdin)["target_directory"])')
cargo build --quiet --locked -p agent-cli --bin openagent
BIN="$TARGET/debug/openagent"
if [ ! -x "$BIN" ]; then BIN="$BIN.exe"; fi
python3 - "$BIN" <<'PY'
import json, subprocess, sys
bin_path = sys.argv[1]
payload = ["", "line1\nline2", 'quote"\'', "--", "-h", "中文", "x" * 100000, "y" * 100000]
code = "import sys,json; print(json.dumps(sys.argv[1:], ensure_ascii=True))"
proc = subprocess.run([bin_path, "__box-exec", "--", sys.executable, "-c", code, *payload], capture_output=True)
out = proc.stdout.decode(errors="replace")
if proc.returncode != 0 or proc.stderr:
    raise SystemExit(f"unexpected exit {proc.returncode} stderr={proc.stderr[:200]!r} stdout={out[:200]!r}")
if "usage:" in out.lower() or "openagent --help" in out.lower():
    raise SystemExit(f"help leaked into output: {out[:200]!r}")
got = json.loads(out)
if got != payload:
    raise SystemExit(f"argv changed: lens {[len(x) for x in payload]} vs {[len(x) for x in got]}")
print("hidden special args ok:", len(payload), "args,", sum(len(x) for x in payload), "bytes")
PY
