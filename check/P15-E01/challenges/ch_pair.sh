TARGET=$(cargo metadata --format-version=1 --no-deps | python3 -c 'import json,sys; print(json.load(sys.stdin)["target_directory"])')
cargo build --quiet --locked -p agent-cli --bin openagent
BIN="$TARGET/debug/openagent"
if [ ! -x "$BIN" ]; then BIN="$BIN.exe"; fi
python3 - "$BIN" <<'PY'
import http.server, json, os, subprocess, sys, tempfile, threading
bin_path = sys.argv[1]
requests = []
class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(n)
        requests.append(body)
        payload = (
            'data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[{"index":0,"delta":{"role":"assistant","content":"ok"},"finish_reason":null}]}\n\n'
            'data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
            'data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}}\n\n'
            'data: [DONE]\n\n'
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def do_GET(self):
        self.send_response(404)
        self.end_headers()
    def log_message(self, *args):
        pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
base_url = f"http://127.0.0.1:{server.server_address[1]}"
with tempfile.TemporaryDirectory() as td:
    home = os.path.join(td, "home")
    user = os.path.join(td, "user")
    os.makedirs(home)
    os.makedirs(user)
    with open(os.path.join(home, "models.toml"), "w") as f:
        f.write(f'''[models.fake]
vendor = "test"
protocol = "openai_compat"
id = "fake-model"
base_url = "{base_url}"
key = {{ env = "OPEN_AGENT_TEST_KEY" }}
window = 128000
price = {{ input = 0, output = 0, cache_read = 0, cache_write = 0 }}
caps = {{ images = false, parallel_tools = true, thinking = false }}
''')
    with open(os.path.join(home, "config.toml"), "w") as f:
        f.write('model = "fake"\n')
    env = dict(os.environ)
    env.update({"OPEN_AGENT_HOME": home, "HOME": user, "USERPROFILE": user, "OPEN_AGENT_TEST_KEY": "test-key"})
    env.pop("ANTHROPIC_API_KEY", None)
    env.pop("DEEPSEEK_API_KEY", None)
    def run(args, stdin=b""):
        return subprocess.run([bin_path, *args], input=stdin, cwd=user, env=env, capture_output=True, timeout=60)
    out_file = os.path.join(td, "put-out")
    r = run(["__reap"], b"x" * 1000)
    if r.returncode != 0:
        raise SystemExit(f"__reap exit {r.returncode}: {r.stderr[:200]!r}")
    r = run(["__box-put", out_file], b"payload")
    if r.returncode != 0 or open(out_file, "rb").read() != b"payload":
        raise SystemExit(f"__box-put failed: rc={r.returncode} stderr={r.stderr[:200]!r}")
    r = run(["__box-exec", "--", sys.executable, "-c", "pass"])
    if r.returncode != 0:
        raise SystemExit(f"__box-exec exit {r.returncode}: {r.stderr[:200]!r}")
    if len(requests) != 0:
        raise SystemExit(f"hidden commands contacted model {len(requests)} times")
    prompts = [
        'say "__box-exec" now',
        'first __box-exec',
        '__BOX-EXEC and __BOX-PUT and __REAP',
        '___box-exec ___box-put ___reap',
        ' __box-exec  __box-put __reap ',
    ]
    def strings(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for v in value.values():
                yield from strings(v)
        elif isinstance(value, list):
            for v in value:
                yield from strings(v)
    for i, prompt in enumerate(prompts, 1):
        r = run(["-p", prompt])
        if r.returncode != 0 or r.stdout != b"ok\n":
            raise SystemExit(f"prompt {i} rc={r.returncode} stdout={r.stdout[:80]!r} stderr={r.stderr[:200]!r}")
        if len(requests) != i:
            raise SystemExit(f"prompt {i} request count {len(requests)} != {i}")
        body = json.loads(requests[-1])
        if not any(s == prompt for s in strings(body)):
            raise SystemExit(f"prompt {i} not sent verbatim: {prompt!r}")
print("pair ok: 3 hidden no requests, 5 prompts verbatim")
server.shutdown()
PY
