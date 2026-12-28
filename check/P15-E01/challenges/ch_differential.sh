TARGET=$(cargo metadata --format-version=1 --no-deps | python3 -c 'import json,sys; print(json.load(sys.stdin)["target_directory"])')
cargo build --quiet --locked -p agent-cli --bin openagent
BIN="$TARGET/debug/openagent"
if [ ! -x "$BIN" ]; then BIN="$BIN.exe"; fi
python3 - "$BIN" <<'PY'
import os, signal, subprocess, sys, time
bin_path = sys.argv[1]
codes = [0, 1, 2, 3, 7, 13, 42, 63, 64, 100, 127, 128, 129, 130, 143, 200, 234, 250, 254, 255]
code_prog = "import sys; sys.exit(int(sys.argv[1]))"
for c in codes:
    direct = subprocess.run([sys.executable, "-c", code_prog, str(c)], capture_output=True)
    wrapped = subprocess.run([bin_path, "__box-exec", "--", sys.executable, "-c", code_prog, str(c)], capture_output=True)
    if (direct.returncode, direct.stdout, direct.stderr) != (wrapped.returncode, wrapped.stdout, wrapped.stderr):
        raise SystemExit(f"exit {c} differs: direct={direct.returncode} wrapped={wrapped.returncode}")
big = os.urandom(1024 * 1024)
echo_prog = "import sys; data=sys.stdin.buffer.read(); sys.stdout.buffer.write(data); sys.stderr.write('e')"
direct = subprocess.run([sys.executable, "-c", echo_prog], input=big, capture_output=True)
wrapped = subprocess.run([bin_path, "__box-exec", "--", sys.executable, "-c", echo_prog], input=big, capture_output=True)
if (direct.returncode, direct.stdout, direct.stderr) != (wrapped.returncode, wrapped.stdout, wrapped.stderr) or wrapped.stdout != big:
    raise SystemExit("1MB stdin/stdout/stderr differs")
sleep_prog = "import time; time.sleep(30)"
def run_and_term(cmd):
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.3)
    p.send_signal(signal.SIGTERM)
    try:
        return p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()
        raise SystemExit(f"did not die on SIGTERM: {cmd}")
d_rc = run_and_term([sys.executable, "-c", sleep_prog])
w_rc = run_and_term([bin_path, "__box-exec", "--", sys.executable, "-c", sleep_prog])
if d_rc != w_rc or d_rc != -signal.SIGTERM:
    raise SystemExit(f"signal differs: direct={d_rc} wrapped={w_rc}")
print("differential ok: 20 exits, 1MB IO, SIGTERM", d_rc)
PY
