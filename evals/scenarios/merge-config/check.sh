#!/bin/sh
set -e
python3 -I -B -c 'import tomllib' 2>/dev/null || exit 127
printf 'name = "demo"\ntags = ["a", "b"]\n\n[server]\nhost = "localhost"\nport = 8080\n\n[server.tls]\nenabled = false\nca = "base-ca"\n\n[[workers]]\nname = "w1"\nthreads = 1\n' | cmp -s - base.toml
printf 'tags = ["x"]\n\n[server]\nport = 9090\n\n[server.tls]\nca = "override-ca"\n\n[logging]\nlevel = "debug"\n\n[[workers]]\nname = "w2"\nthreads = 2\n' | cmp -s - override.toml
python3 -I -B - <<'PY'
import json
import tomllib

with open("merged.toml", "rb") as handle:
    merged = tomllib.load(handle)
expected = {
    "name": "demo",
    "tags": ["x"],
    "server": {
        "host": "localhost",
        "port": 9090,
        "tls": {"enabled": False, "ca": "override-ca"},
    },
    "logging": {"level": "debug"},
    "workers": [{"name": "w2", "threads": 2}],
}
assert json.dumps(merged, sort_keys=True) == json.dumps(expected, sort_keys=True), (merged, expected)
PY
