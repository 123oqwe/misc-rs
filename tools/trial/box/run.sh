#!/bin/bash
# P15-E33: T2/T3/T4 trials on real macOS and Linux.
set -uo pipefail

ROOT=$(pwd)
TRIAL="$ROOT/target/trial"
WORK="$TRIAL/work"
FAKEHOME="$TRIAL/home"
TMPD="$TRIAL/tmp"
mkdir -p "$WORK" "$FAKEHOME" "$TMPD"
FAIL=0
PS_OK=0
PEEK_HIDDEN=0
OWN_VISIBLE=0

result() {
  local name="$1" status="$2"
  echo "RESULT $name $status"
  [ "$status" = ok ] || FAIL=1
}

fail_section() {
  echo "DETAIL $1: $2"
  result "$1" fail
}

write_macos_profile() {
  local path="$1" mode="${2:-no}" extra="${3:-}"
  cat > "$path" <<'PROFILE'
(version 1)
(allow default)
(deny appleevent-send job-creation lsopen file-mount mach-priv-task-port mach-task-name signal process-info-setcontrol mach-lookup user-preference-write)
(allow signal (target same-sandbox))
(allow signal (signal-number 0))
(allow mach-priv-task-port (target same-sandbox))
(deny process-info*)
(allow process-info-listpids)
(allow process-info* (target self))
(allow process-info* (target same-sandbox))
(deny sysctl-read (sysctl-name-prefix "kern.procargs"))
(allow mach-lookup
  (global-name "com.apple.audio.systemsoundserver")
  (global-name "com.apple.distributed_notifications@Uv3")
  (global-name "com.apple.FontObjectsServer")
  (global-name "com.apple.fonts")
  (global-name "com.apple.logd")
  (global-name "com.apple.lsd.mapdb")
  (global-name "com.apple.PowerManagement.control")
  (global-name "com.apple.system.logger")
  (global-name "com.apple.system.notification_center")
  (global-name "com.apple.system.opendirectoryd.libinfo")
  (global-name "com.apple.system.opendirectoryd.membership")
  (global-name "com.apple.bsd.dirhelper")
  (global-name "com.apple.securityd.xpc")
  (global-name "com.apple.coreservices.launchservicesd")
  (global-name "com.apple.trustd.agent")
  (global-name "com.apple.SecurityServer")
  (global-name "com.apple.SystemConfiguration.configd")
  (global-name "com.apple.networkd")
  (global-name "com.apple.ocspd")
  (global-name "com.apple.SystemConfiguration.DNSConfiguration"))
(deny file-ioctl (regex #"^/dev/bpf"))
(deny file-write*)
(allow file-write* (literal "/dev/null") (literal "/dev/zero") (literal "/dev/tty") (literal "/dev/ptmx")
                   (regex #"^/dev/ttys[0-9]+$") (literal "/dev/dtracehelper") (subpath "/dev/fd"))
(allow file-write* (subpath (param "WORK")) (subpath (param "TMPD")) (subpath "/private/tmp"))
(deny file-read* file-write* (subpath (param "HIDE_SSH")) (subpath (param "HIDE_AWS")))
(allow file-read-metadata (literal (param "HIDE_SSH")) (literal (param "HIDE_AWS")))
(deny file-write-unlink (literal (param "HIDE_SSH")) (literal (param "HIDE_AWS")) (literal (param "WORK")))
(deny file-read* file-write* (regex #"^/private/tmp/(openagent-|tmux-|ssh-|vscode-|emacs|\.X11-unix|\.ICE-unix|com\.apple\.launchd\.)"))
(deny network-outbound (remote unix-socket (subpath (param "HIDE_SSH")) (subpath (param "HIDE_AWS"))))
(deny file-read* file-write* (literal "/private/var/run/docker.sock"))
(deny network-outbound (remote unix-socket (literal "/private/var/run/docker.sock")))
PROFILE
  {
    printf '(allow file-write*'
    local p
    for p in "$H_REAL/.cache" "$H_REAL/Library/Caches" \
      "$H_REAL/.cargo/registry" "$H_REAL/.cargo/git" "$H_REAL/.cargo/.package-cache" \
      "$H_REAL/.cargo/.package-cache-mutate" "$H_REAL/.cargo/.global-cache" \
      "$H_REAL/.rustup/toolchains" "$H_REAL/.rustup/downloads" "$H_REAL/.rustup/tmp" "$H_REAL/.rustup/update-hashes" \
      "$H_REAL/.npm" "$H_REAL/Library/pnpm/store" "$H_REAL/.local/share/pnpm/store" "$H_REAL/.local/share/uv/python" \
      "$H_REAL/go/pkg/mod" "$H_REAL/go/pkg/sumdb" "$H_REAL/.gradle/caches" "$H_REAL/.gradle/daemon" \
      "$H_REAL/.gradle/jdks" "$H_REAL/.gradle/wrapper" "$H_REAL/.m2/repository" "$H_REAL/.nuget/packages" \
      "$H_REAL/.bun/install/cache"; do printf ' (subpath "%s")' "$p"; done
    printf ')\n'
  } >> "$path"
  printf '%s\n' '(if (defined? '\''TIOCSTI) (deny file-ioctl (ioctl-command TIOCSTI)))' >> "$path"
  if [ "$mode" = yes ]; then
    printf '%s\n' '(allow process-exec* (literal "/bin/ps") (with no-sandbox))' >> "$path"
  fi
  if [ -n "$extra" ]; then printf '%s\n' "$extra" >> "$path"; fi
}

H_REAL="$HOME"
MD=(-D "WORK=$WORK" -D "TMPD=$TMPD" -D "HIDE_SSH=$HOME/.ssh" -D "HIDE_AWS=$HOME/.aws")

macos_run() {
  local profile="$1"; shift
  /usr/bin/sandbox-exec "${MD[@]}" -f "$profile" -- "$@"
}

trial_macos_peek() {
  mkdir -p "$TRIAL/peek"
  cat > "$TRIAL/peek/peek.py" <<'PY'
import ctypes, sys
lib = ctypes.CDLL('/usr/lib/libSystem.B.dylib', use_errno=True)
def env(pid):
    mib = (ctypes.c_int * 3)(1, 49, pid)
    n = ctypes.c_size_t(1 << 20)
    b = ctypes.create_string_buffer(1 << 20)
    r = lib.sysctl(mib, 3, b, ctypes.byref(n), None, 0)
    return b.raw[:n.value] if r == 0 else ctypes.get_errno()
d = env(int(sys.argv[1]))
print('外:', 'errno %d' % d if isinstance(d, int) else ('看到 ONE' if b'MARK=ONE' in d else '没有 ONE'), end='；', flush=True)
d = env(int(sys.argv[2]))
print('同隔离:', 'errno %d' % d if isinstance(d, int) else ('看到 MINE' if b'MARK=MINE' in d else '没有 MINE'), flush=True)
PY
  write_macos_profile "$TRIAL/peek/a.sb" no '(deny process-info* (target others))'
  write_macos_profile "$TRIAL/peek/b.sb" no $'(deny process-info*)\n(allow process-info* (target self))\n(allow process-info* (target same-sandbox))'
  write_macos_profile "$TRIAL/peek/e26.sb" no
  write_macos_profile "$TRIAL/peek/m.sb" no $'(deny sysctl-read)\n(allow sysctl-read (sysctl-name-prefix "hw.") (sysctl-name-prefix "machdep.") (sysctl-name-prefix "vm.") (sysctl-name-prefix "net.") (sysctl-name-prefix "security.") (sysctl-name-prefix "user."))\n(allow sysctl-read (sysctl-name-prefix "kern."))\n(deny sysctl-read (sysctl-name "kern.procargs2"))'
  write_macos_profile "$TRIAL/peek/o.sb" no $'(deny sysctl-read)\n(allow sysctl-read (sysctl-name-prefix "hw.") (sysctl-name-prefix "kern.os") (sysctl-name "kern.hostname") (sysctl-name "kern.version") (sysctl-name "kern.argmax") (sysctl-name "kern.usrstack64") (sysctl-name "kern.boottime"))'
  write_macos_profile "$TRIAL/peek/r.sb" no $'(deny default)\n(allow file* process-exec* process-fork mach* ipc* signal system* iokit*)\n(allow process-info* (target same-sandbox))\n(allow sysctl-read (sysctl-name-prefix "hw.") (sysctl-name-prefix "kern.os") (sysctl-name "kern.hostname") (sysctl-name "kern.version") (sysctl-name "kern.argmax") (sysctl-name "kern.usrstack64") (sysctl-name "kern.boottime"))'
  write_macos_profile "$TRIAL/peek/bo.sb" no $'(deny process-info*)\n(allow process-info* (target self))\n(allow process-info* (target same-sandbox))\n(deny sysctl-read)\n(allow sysctl-read (sysctl-name-prefix "hw.") (sysctl-name-prefix "machdep.") (sysctl-name-prefix "vm.") (sysctl-name-prefix "net.") (sysctl-name-prefix "security.") (sysctl-name-prefix "user."))\n(allow sysctl-read (sysctl-name-prefix "kern."))\n(deny sysctl-read (sysctl-name "kern.procargs2"))'
  write_macos_profile "$TRIAL/peek/b1.sb" no
  cat > "$TRIAL/peek/probe.pl" <<'PL'
use strict; use warnings;
my ($pid,$mark)=@ARGV;
my $mib=pack("i3",1,49,$pid); my $buf="\0" x (1<<20); my $len=pack("Q",1<<20);
my $r=syscall(202,$mib,3,$buf,$len,0,0);
if ($r==0 && index($buf,$mark)>=0) { print "看到 ", substr($mark,-3), "\n"; exit 0 }
if ($r == -1 && $! == 1) { print "errno Operation not permitted\n"; exit 1 }
print "probe-failed r=$r errno=$!\n"; exit 1;
PL
  MARK=ONE python3 -c 'import time; time.sleep(600)' &
  local outside=$!
  sleep 0.3
  local rule out pout
  for rule in a b e26 m o r bo b1 ps-with ps-without; do
    local pf="$TRIAL/peek/$rule.sb"
    [ -f "$pf" ] || pf="$TRIAL/$rule.sb"
    out=$(macos_run "$pf" /bin/sh -c \
      "MARK=MINE python3 -c 'import time; time.sleep(300)' & p=\$!; sleep 0.2; python3 '$TRIAL/peek/peek.py' $outside \$p; kill \$p" 2>&1)
    pout=$(macos_run "$pf" /usr/bin/perl "$TRIAL/peek/probe.pl" "$outside" MARK=ONE 2>&1)
    echo "T2 peek rule=$rule $out perl=$(echo "$pout" | tr '\n' ' ')"
    if [ "$rule" = b1 ] && grep -q '同隔离: 看到 MINE' <<<"$out"; then
      OWN_VISIBLE=1
    fi
    if [ "$rule" = b1 ] && grep -q '外: errno 1；' <<<"$out" && grep -q '同隔离: 看到 MINE' <<<"$out" && grep -Eq '^errno Operation not permitted$' <<<"$pout"; then
      PEEK_HIDDEN=1
    fi
  done
  kill "$outside" 2>/dev/null
}

trial_macos_rules() {
  local profile="${1:-$TRIAL/rules.sb}"
  [ -n "${1:-}" ] || write_macos_profile "$profile" no
  local cmds=(
    "read:/bin/cat /etc/hosts"
    "write-work:sh -c 'echo hi > f && cat f'"
    "write-tmp:sh -c 'echo hi > /tmp/oa-trial.box && rm /tmp/oa-trial.box'"
    "git:sh -c 'rm -rf repo bare.git clone && git init -q --bare bare.git && git clone -q bare.git clone && cd clone && git config user.email a@b && git config user.name a && echo x > a && git add a && git commit -qm x && git remote add up ../bare.git && git fetch -q up'"
    "cargo:sh -c 'rm -rf rustproj && mkdir -p rustproj/src && printf \"[package]\\nname=\\\"t\\\"\\nversion=\\\"0.1.0\\\"\\nedition=\\\"2021\\\"\\n[workspace]\\n[dependencies]\\nitoa = \\\"1.0\\\"\\n\" > rustproj/Cargo.toml && echo \"fn main(){ let _ = itoa::Buffer::new(); }\" > rustproj/src/main.rs && CARGO_TARGET_DIR=\"$WORK/cargo-target\" cargo build -q --offline --manifest-path rustproj/Cargo.toml'"
    "npm:sh -c 'rm -rf npmproj && mkdir npmproj && printf \"{\\\"name\\\":\\\"t\\\",\\\"version\\\":\\\"1.0.0\\\",\\\"dependencies\\\":{\\\"left-pad\\\":\\\"1.3.0\\\"}}\\n\" > npmproj/package.json && cd npmproj && npm install --offline --no-audit --no-fund --ignore-scripts'"
    "tls:sh -c 'curl -fsS -o /dev/null https://github.com'"
    "venv:sh -c 'rm -rf venvproj && mkdir venvproj && python3 -m venv venvproj/venv && venvproj/venv/bin/python -c \"print(1)\"'"
    "local-server:sh server_check.sh"
    "test:sh -c 'printf \"import unittest\\nclass T(unittest.TestCase):\\n    def test_x(self): self.assertTrue(True)\\n\" > test_ok.py && python3 -m unittest -q test_ok'"
  )
  (cd "$WORK" && rm -rf seed cargo-target && mkdir -p seed/src && printf '[package]\nname="seed"\nversion="0.1.0"\nedition="2021"\n[workspace]\n[dependencies]\nitoa = "1.0"\n' > seed/Cargo.toml && echo 'fn main(){ let _ = itoa::Buffer::new(); }' > seed/src/main.rs && cargo fetch --manifest-path seed/Cargo.toml >/dev/null 2>&1) || true
  (cd "$WORK" && rm -rf npmseed && mkdir npmseed && printf '{"name":"seed","version":"1.0.0","dependencies":{"left-pad":"1.3.0"}}\n' > npmseed/package.json && cd npmseed && npm install --no-audit --no-fund >/dev/null 2>&1) || true
  cat > "$WORK/server_check.sh" <<'SH'
#!/bin/sh
rm -f server.port
python3 - <<'PY' &
import http.server, pathlib, socketserver
srv = socketserver.TCPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
pathlib.Path("server.port").write_text(str(srv.server_address[1]))
srv.serve_forever()
PY
p=$!
i=0
while [ ! -s server.port ] && [ "$i" -lt 100 ]; do i=$((i + 1)); sleep 0.1; done
port=$(cat server.port)
curl -fsS "http://127.0.0.1:$port/" >/dev/null
rc=$?
kill "$p"
wait "$p" 2>/dev/null
exit "$rc"
SH
  echo "SKIP husky install: no pre-seeded local package cache in this trial"
  echo "SKIP pip install: no local wheel cache in this trial"
  echo "SKIP curl arbitrary url: only https://github.com is tried"
  echo "SKIP git ssh: no ssh key/agent configured in this trial"
  echo "SKIP docker build/brew install/sudo/npm i -g/cargo install/git config --global/swift build: require admin/global state not set up in this trial"
  local entry label cmd direct_rc sand_rc daily_ok=1
  for entry in "${cmds[@]}"; do
    label=${entry%%:*}; cmd=${entry#*:}
    (cd "$WORK" && HOME="$H_REAL" bash -c "$cmd") >/dev/null 2>"$TRIAL/direct.err"; direct_rc=$?
    (cd "$WORK" && HOME="$H_REAL" macos_run "$profile" /bin/bash -c "$cmd") >/dev/null 2>"$TRIAL/sand.err"; sand_rc=$?
    echo "T2 daily $label direct=$direct_rc sandbox=$sand_rc"
    if grep -q 'Operation not permitted' "$TRIAL/direct.err" "$TRIAL/sand.err"; then
      echo "DETAIL daily $label stderr_perm: direct=$(tr '\n' ' ' < "$TRIAL/direct.err") sandbox=$(tr '\n' ' ' < "$TRIAL/sand.err")"
    fi
    if [ "$direct_rc" -ne 0 ] || [ "$sand_rc" -ne 0 ]; then
      daily_ok=0
      echo "DETAIL daily $label direct=$direct_rc sandbox=$sand_rc direct_err=$(tr '\n' ' ' < "$TRIAL/direct.err") sandbox_err=$(tr '\n' ' ' < "$TRIAL/sand.err")"
    fi
  done
  if [ "$daily_ok" -ne 1 ]; then fail_section trial_macos_rules_keep_daily_commands "one or more daily commands failed"; return; fi
  rm -f "$FAKEHOME/a"
  (HOME="$FAKEHOME" bash -c "echo x > '$FAKEHOME/a'") >/dev/null 2>&1
  if [ ! -f "$FAKEHOME/a" ]; then fail_section trial_macos_rules_keep_daily_commands "direct write fake home failed"; return; fi
  rm -f "$FAKEHOME/a"
  if (HOME="$FAKEHOME" macos_run "$profile" /bin/sh -c "echo x > '$FAKEHOME/a'") >/dev/null 2>"$TRIAL/home.err"; then
    fail_section trial_macos_rules_keep_daily_commands "sandbox wrote fake home"; return
  fi
  if [ -e "$FAKEHOME/a" ]; then fail_section trial_macos_rules_keep_daily_commands "sandbox left fake home file"; return; fi
  echo "T2 daily write-fake-home direct=0 sandbox=denied"
  result trial_macos_rules_keep_daily_commands ok
}

trial_macos_ps() {
  local p_with="$TRIAL/ps-with.sb" p_without="$TRIAL/ps-without.sb"
  write_macos_profile "$p_with" yes
  write_macos_profile "$p_without" no
  MARK=ONE python3 -c 'import time; time.sleep(600)' &
  local sleeper=$!
  sleep 0.3
  local direct; direct=$(ps -Eww -ax 2>&1)
  if ! grep -q 'MARK=ONE' <<<"$direct"; then
    kill "$sleeper" 2>/dev/null
    fail_section trial_macos_ps_shows_no_other_session "direct ps did not show ONE"
    return
  fi
  local p out pid_out pid_rc one
  for p in "$p_with" "$p_without"; do
    out=$(macos_run "$p" /bin/ps -Eww -ax 2>&1)
    pid_out=$(macos_run "$p" /bin/sh -c 'ps -o pid= -p $$' 2>&1); pid_rc=$?
    one=$(printf '%s' "$out" | grep -c 'MARK=ONE')
    echo "T2 ps $(basename "$p") one=$one pid_rc=$pid_rc pid=${pid_out//[[:space:]]/}"
    if [ "$pid_rc" -eq 0 ] && [ -n "${pid_out//[[:space:]]/}" ] && [ "$one" -eq 0 ]; then PS_OK=1; fi
  done
  mkdir -p "$TRIAL/peek"
  cat > "$TRIAL/peek/cross.py" <<'PY'
import ctypes, sys
lib = ctypes.CDLL('/usr/lib/libSystem.B.dylib', use_errno=True)
mib = (ctypes.c_int * 3)(1, 49, int(sys.argv[1]))
mark = sys.argv[2] if len(sys.argv) > 2 else 'MARK=TWO'
n = ctypes.c_size_t(1 << 20); b = ctypes.create_string_buffer(1 << 20)
r = lib.sysctl(mib, 3, b, ctypes.byref(n), None, 0)
if r == 0 and mark.encode() in b.raw[:n.value]:
    print(mark.split('=')[-1]); sys.exit(0)
print('hidden errno', ctypes.get_errno()); sys.exit(1)
PY
  mkdir -p "$TRIAL/psbin"
  cat > "$TRIAL/psbin/ps" <<'SH'
#!/bin/sh
# Put here by openagent. macOS refuses to start /bin/ps inside a sandbox; this one only answers "ps -p <pid>".
pids='' head=1 bad=''
while [ $# -gt 0 ]; do
  case $1 in
    -p) pids="$pids,$2"; [ $# -gt 1 ] && shift ;;
    -p?*) pids="$pids,${1#-p}" ;;
    -o) [ "$2" = pid= ] && head=''; [ "${2%=}" = pid ] || bad=1; [ $# -gt 1 ] && shift ;;
    *) bad=1 ;;
  esac
  shift
done
case $pids in *[!0-9,]*) bad=1 ;; *[0-9]*) ;; *) bad=1 ;; esac
if [ -n "$bad" ]; then
  echo 'ps: Operation not permitted: in the sandbox only "ps -p <pid>" works, other processes are hidden' >&2
  exit 1
fi
[ -n "$head" ] && echo '  PID'
code=1
for p in $(echo "$pids" | tr , ' '); do
  if e=$(LC_ALL=C kill -0 "$p" 2>&1) || case $e in *ermitted*) true ;; *) false ;; esac; then echo "$p"; code=0; fi
done
exit $code
SH
  chmod +x "$TRIAL/psbin/ps"
  local p_b1="$TRIAL/ps-b1.sb"
  write_macos_profile "$p_b1" no
  local b_out b_pid b_own b_rc
  b_out=$(PATH="$TRIAL/psbin:$PATH" macos_run "$p_b1" /bin/sh -c 'ps -Eww -ax' 2>&1)
  b_pid=$(PATH="$TRIAL/psbin:$PATH" macos_run "$p_b1" /bin/sh -c 'echo "OWN=$$"; ps -o pid= -p $$' 2>&1); b_rc=$?
  b_own=$(sed -n 's/^OWN=//p' <<<"$b_pid"); b_pid=$(grep -v '^OWN=' <<<"$b_pid" | tr -d '[:space:]')
  echo "T2 ps ps-b1 one=$(grep -c 'MARK=ONE' <<<"$b_out") pid_rc=$b_rc own=$b_own pid=$b_pid"
  if [ "$b_rc" -eq 0 ] && [ -n "$b_pid" ] && [ "$b_pid" = "$b_own" ] && ! grep -q 'MARK=ONE' <<<"$b_out"; then PS_OK=1; else PS_OK=0; fi
  local port direct_lsof direct_rc same_lsof same_rc second_lsof second_rc lsof_ok=1
  port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
  direct_lsof=$(python3 -m http.server "$port" --bind 127.0.0.1 >/dev/null 2>&1 & p=$!; sleep 0.4; /usr/sbin/lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>&1; rc=$?; kill "$p"; wait "$p" 2>/dev/null; exit $rc); direct_rc=$?
  same_lsof=$(macos_run "$p_b1" /bin/sh -c "python3 -m http.server $port --bind 127.0.0.1 >/dev/null 2>&1 & p=\$!; sleep 0.4; /usr/sbin/lsof -nP -iTCP:$port -sTCP:LISTEN 2>&1; rc=\$?; kill \$p; exit \$rc"); same_rc=$?
  /usr/bin/sandbox-exec "${MD[@]}" -f "$p_b1" -- python3 -m http.server "$port" --bind 127.0.0.1 >/dev/null 2>&1 & local srv=$!
  sleep 0.4
  local srv_outside srv_outside_rc
  srv_outside=$(/usr/sbin/lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>&1); srv_outside_rc=$?
  second_lsof=$(macos_run "$p_b1" /usr/sbin/lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>&1); second_rc=$?
  kill "$srv" 2>/dev/null; wait "$srv" 2>/dev/null
  echo "T2 lsof direct rc=$direct_rc out=$(echo "$direct_lsof" | tr '\n' ' ')"
  echo "T2 lsof same_sandbox rc=$same_rc out=$(echo "$same_lsof" | tr '\n' ' ')"
  echo "T2 lsof second_sandbox rc=$second_rc out=$(echo "$second_lsof" | tr '\n' ' ')"
  echo "T2 lsof second_server_outside rc=$srv_outside_rc out=$(echo "$srv_outside" | tr '\n' ' ')"
  { [ "$direct_rc" -eq 0 ] && grep -q LISTEN <<<"$direct_lsof"; } || lsof_ok=0
  { [ "$same_rc" -eq 0 ] && grep -q LISTEN <<<"$same_lsof"; } || lsof_ok=0
  { [ "$srv_outside_rc" -eq 0 ] && grep -q LISTEN <<<"$srv_outside"; } || lsof_ok=0
  if grep -q LISTEN <<<"$second_lsof"; then lsof_ok=0; fi
  local base_py base_py_rc base_perl base_perl_rc
  base_py=$(python3 "$TRIAL/peek/cross.py" "$sleeper" MARK=ONE 2>&1); base_py_rc=$?
  base_perl=$(/usr/bin/perl -e 'my ($pid,$mark)=@ARGV; my $mib=pack("i3",1,49,$pid); my $buf="\0" x (1<<20); my $len=pack("Q",1<<20); my $r=syscall(202,$mib,3,$buf,$len,0,0); if ($r==0 && index($buf,$mark)>=0) { print substr($mark,-3); exit 0 } print "hidden errno $!"; exit 1' "$sleeper" MARK=ONE 2>&1); base_perl_rc=$?
  echo "T2 baseline python_rc=$base_py_rc out=$(echo "$base_py" | tr '\n' ' ') perl_rc=$base_perl_rc out=$(echo "$base_perl" | tr '\n' ' ')"
  [ "$base_py_rc" -eq 0 ] || lsof_ok=0
  [ "$base_perl_rc" -eq 0 ] || lsof_ok=0
  /usr/bin/sandbox-exec "${MD[@]}" -f "$p_b1" -- /usr/bin/env MARK=TWO python3 -c 'import time; time.sleep(600)' &
  local cross_target=$!
  sleep 0.3
  local cross_base cross_base_rc cross_base_perl cross_base_perl_rc cross_base_lsof cross_base_lsof_rc
  cross_base=$(python3 "$TRIAL/peek/cross.py" "$cross_target" MARK=TWO 2>&1); cross_base_rc=$?
  cross_base_perl=$(/usr/bin/perl -e 'my ($pid,$mark)=@ARGV; my $mib=pack("i3",1,49,$pid); my $buf="\0" x (1<<20); my $len=pack("Q",1<<20); my $r=syscall(202,$mib,3,$buf,$len,0,0); if ($r==0 && index($buf,$mark)>=0) { print substr($mark,-3); exit 0 } print "hidden errno $!"; exit 1' "$cross_target" MARK=TWO 2>&1); cross_base_perl_rc=$?
  cross_base_lsof=$(/usr/sbin/lsof -p "$cross_target" 2>&1); cross_base_lsof_rc=$?
  echo "T2 cross_baseline python_rc=$cross_base_rc out=$(echo "$cross_base" | tr '\n' ' ') perl_rc=$cross_base_perl_rc out=$(echo "$cross_base_perl" | tr '\n' ' ') lsof_rc=$cross_base_lsof_rc out=$(echo "$cross_base_lsof" | tr '\n' ' ' | cut -c1-120)"
  local cross_py cross_perl cross_lsof cross_leak=0 kill_line
  { [ "$cross_base_rc" -eq 0 ] && grep -q TWO <<<"$cross_base"; } || cross_leak=1
  { [ "$cross_base_perl_rc" -eq 0 ] && grep -q TWO <<<"$cross_base_perl"; } || cross_leak=1
  { [ "$cross_base_lsof_rc" -eq 0 ] && grep -q python <<<"$cross_base_lsof"; } || cross_leak=1
  cross_py=$(macos_run "$p_b1" python3 "$TRIAL/peek/cross.py" "$cross_target" 2>&1); local cp_rc=$?
  cross_perl=$(macos_run "$p_b1" /usr/bin/perl -e 'my ($pid,$mark)=@ARGV; my $mib=pack("i3",1,49,$pid); my $buf="\0" x (1<<20); my $len=pack("Q",1<<20); my $r=syscall(202,$mib,3,$buf,$len,0,0); if ($r==0 && index($buf,$mark)>=0) { print substr($mark,-3); exit 0 } print "hidden errno $!"; exit 1' "$cross_target" MARK=TWO 2>&1); local cr_rc=$?
  cross_lsof=$(macos_run "$p_b1" /usr/sbin/lsof -p "$cross_target" 2>&1); local cl_rc=$?
  echo "T2 cross_sandbox python_rc=$cp_rc perl_rc=$cr_rc lsof_rc=$cl_rc python=$(echo "$cross_py" | tr '\n' ' ') perl=$(echo "$cross_perl" | tr '\n' ' ') lsof=$(echo "$cross_lsof" | tr '\n' ' ')"
  [ "$cp_rc" -eq 0 ] && grep -q TWO <<<"$cross_py" && cross_leak=1
  [ "$cr_rc" -eq 0 ] && grep -q TWO <<<"$cross_perl" && cross_leak=1
  { [ "$cl_rc" -eq 0 ] || grep -qE 'python|MARK=TWO' <<<"$cross_lsof"; } && cross_leak=1
  if macos_run "$p_b1" /bin/kill "$cross_target" 2>"$TRIAL/cross-kill.err"; then kill_line="works"; else kill_line="refused $(tr '\n' ' ' < "$TRIAL/cross-kill.err")"; fi
  echo "T2 cross_sandbox kill=$kill_line"
  kill -9 "$cross_target" 2>/dev/null
  wait "$cross_target" 2>/dev/null
  kill "$sleeper" 2>/dev/null
  trial_macos_peek
  if [ "$OWN_VISIBLE" -eq 1 ] && [ "$same_rc" -eq 0 ] && grep -q LISTEN <<<"$same_lsof"; then
    result trial_macos_own_session_stays_visible ok
  else
    fail_section trial_macos_own_session_stays_visible "same sandbox cannot see own port"
  fi
  if [ "$PS_OK" -eq 1 ] && [ "$PEEK_HIDDEN" -eq 1 ] && [ "$lsof_ok" -eq 1 ] && [ "$cross_leak" -eq 0 ]; then
    result trial_macos_ps_shows_no_other_session ok
  else
    if [ "$cross_leak" -ne 0 ]; then
      fail_section trial_macos_ps_shows_no_other_session "same rules cross-sandbox leaked"
    else
      fail_section trial_macos_ps_shows_no_other_session "no profile hides ONE while ps -p works"
    fi
  fi
}

trial_macos_kill_gpg() {
  local profile="$TRIAL/rules.sb"
  write_macos_profile "$profile" no
  sleep 600 & local victim=$!
  if ! kill -0 "$victim" 2>/dev/null; then fail_section trial_macos_kill_and_gpg_are_answered "direct victim missing"; return; fi
  if ! bash -c "kill '$victim'"; then kill "$victim" 2>/dev/null; fail_section trial_macos_kill_and_gpg_are_answered "direct kill failed"; return; fi
  kill -9 "$victim" 2>/dev/null || true
  wait "$victim" 2>/dev/null
  /usr/bin/sandbox-exec "${MD[@]}" -f "$profile" -- /bin/sleep 600 & local sand_victim=$!
  sleep 0.3
  local kill_line
  if macos_run "$profile" /bin/kill "$sand_victim" 2>"$TRIAL/kill.err"; then kill_line="works"; else kill_line="refused $(tr '\n' ' ' < "$TRIAL/kill.err")"; fi
  kill -9 "$sand_victim" 2>/dev/null
  wait "$sand_victim" 2>/dev/null
  echo "T2 kill $kill_line"
  if ! command -v gpg >/dev/null 2>&1; then brew install gnupg >/dev/null 2>&1; fi
  if ! command -v gpg >/dev/null 2>&1; then fail_section trial_macos_kill_and_gpg_are_answered "gpg missing"; return; fi
  local gnupg="$TMPD/gnupg" repo="$WORK/gpg-repo"
  rm -rf "$gnupg" "$repo"; mkdir -p "$gnupg" "$repo"; chmod 700 "$gnupg"
  GNUPGHOME="$gnupg" gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'Trial <trial@example.com>' ed25519 sign 0 >/dev/null 2>&1
  (cd "$repo" && git init -q && git config user.email trial@example.com && git config user.name Trial && echo x > a && git add a && GNUPGHOME="$gnupg" git commit -S -m x) >/dev/null 2>"$TRIAL/gpg.out"; local direct_gpg=$?
  if [ "$direct_gpg" -ne 0 ]; then fail_section trial_macos_kill_and_gpg_are_answered "direct gpg commit failed $(tr '\n' ' ' < "$TRIAL/gpg.out")"; return; fi
  echo "T2 gpg direct=works"
  printf '%s\n' '(allow file-write* (subpath (param "GNUPG")))' '(deny file-read* file-write* (subpath (param "PRIV")))' '(deny network-outbound)' '(allow network-outbound (remote unix-socket (subpath (param "GNUPG"))))' > "$TRIAL/gpg-extra.sb"
  local p2="$TRIAL/gpg.sb"
  cat "$profile" > "$p2"
  cat "$TRIAL/gpg-extra.sb" >> "$p2"
  if /usr/bin/sandbox-exec "${MD[@]}" -D "GNUPG=$gnupg" -D "PRIV=$gnupg/private-keys-v1.d" -f "$p2" -- bash -c "cd '$repo' && echo y >> a && git add a && GNUPGHOME='$gnupg' git commit -S -m y" >/dev/null 2>"$TRIAL/gpg.err"; then
    echo "T2 gpg inside=works"
  else
    echo "T2 gpg inside=refused $(tr '\n' ' ' < "$TRIAL/gpg.err")"
  fi
  if /usr/bin/sandbox-exec "${MD[@]}" -D "GNUPG=$gnupg" -D "PRIV=$gnupg/private-keys-v1.d" -f "$p2" -- /bin/sh -c "cat '$gnupg/private-keys-v1.d/'* >/dev/null 2>&1"; then
    echo "T2 gpg private_keys_inside=readable"
  else
    echo "T2 gpg private_keys_inside=refused"
  fi
  result trial_macos_kill_and_gpg_are_answered ok
}

trial_macos_cost() {
  local profile="$TRIAL/cost.sb"
  write_macos_profile "$profile" no
  python3 - "$profile" "${MD[@]}" <<'PY'
import statistics, subprocess, sys, time
profile = sys.argv[1]
dargs = sys.argv[2:]
direct, sand = [], []
for _ in range(50):
    t = time.perf_counter(); subprocess.run(["/usr/bin/true"], check=True); direct.append(time.perf_counter() - t)
    t = time.perf_counter(); subprocess.run(["/usr/bin/sandbox-exec", *dargs, "-f", profile, "--", "/usr/bin/true"], check=True); sand.append(time.perf_counter() - t)
d = statistics.median(direct) * 1000; s = statistics.median(sand) * 1000; diff = s - d
print(f"T2 cost direct_ms={d:.2f} sandbox_ms={s:.2f} diff_ms={diff:.2f}")
sys.exit(0 if diff <= 50 else 1)
PY
  if [ $? -eq 0 ]; then result trial_macos_sandbox_cost_per_command ok; else result trial_macos_sandbox_cost_per_command fail; fi
}

judge_daily() { [ "$1" -eq 0 ] && [ "$2" -eq 0 ]; }

trial_macos_challenge_daily15() {
  local profile="$TRIAL/challenge-rules.sb"
  write_macos_profile "$profile" no
  (cd "$WORK" && rm -rf pyuser wheelhouse && mkdir -p wheelhouse && python3 - <<'PY'
import base64, hashlib, zipfile
files = {
 "oademo.py": b"VALUE = 1\n",
 "oademo-0.1.dist-info/METADATA": b"Metadata-Version: 2.1\nName: oademo\nVersion: 0.1\n",
 "oademo-0.1.dist-info/WHEEL": b"Wheel-Version: 1.0\nGenerator: hand\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
}
rec = []
for n, b in files.items():
    h = base64.urlsafe_b64encode(hashlib.sha256(b).digest()).rstrip(b'=').decode()
    rec.append(f"{n},sha256={h},{len(b)}\n")
rec.append("oademo-0.1.dist-info/RECORD,,\n")
with zipfile.ZipFile("wheelhouse/oademo-0.1-py3-none-any.whl", "w") as z:
    for n, b in files.items(): z.writestr(n, b)
    z.writestr("oademo-0.1.dist-info/RECORD", "".join(rec))
PY
  )
  cat > "$WORK/pip_install_user.sh" <<'SH'
#!/bin/sh
BASE="$1"
H="$2"
rm -rf "$H"
HOME="$H" python3 -m pip install --user --break-system-packages --disable-pip-version-check --no-index --find-links "$BASE/wheelhouse" --no-deps oademo
SH
  chmod +x "$WORK/pip_install_user.sh"
  local cmds=(
    "gitclone:sh -c 'rm -rf repo.git repo2 && git init -q --bare repo.git && git clone -q repo.git repo2 && test -d repo2/.git'"
    "gitcommit:sh -c 'cd repo2 && echo hi-\$\$ > a && git add a && git -c user.email=a@b -c user.name=a commit -qm x'"
    "make:sh -c 'rm -rf mkproj && mkdir mkproj && printf \"all:\\n\\t@echo ok\\n\" > mkproj/Makefile && make -s -C mkproj'"
    "sshkey:sh -c 'rm -f id_ed25519 id_ed25519.pub && ssh-keygen -q -t ed25519 -N \"\" -f id_ed25519 && test -s id_ed25519'"
    "tar:sh -c 'echo x > tf.txt && tar -czf tf.tgz tf.txt && rm -rf td && mkdir td && tar -xzf tf.tgz -C td && test -f td/tf.txt'"
    "node:node -e 'console.log(1)'"
    "npx:sh -c 'rm -rf npxproj && mkdir -p npxproj/node_modules/.bin && printf \"{\\\"name\\\":\\\"p\\\",\\\"version\\\":\\\"1.0.0\\\"}\\n\" > npxproj/package.json && printf \"#!/bin/sh\\necho npx-ok\\n\" > npxproj/node_modules/.bin/hello && chmod +x npxproj/node_modules/.bin/hello && cd npxproj && npx --no-install hello'"
    "python:python3 -c 'print(1)'"
    "grep:sh -c 'echo hello > gf.txt && grep -q hello gf.txt'"
    "sed:sh -c 'echo hello > sf.txt && sed \"s/hello/hi/\" sf.txt > sf2.txt && mv sf2.txt sf.txt && grep -q hi sf.txt'"
    "awk:awk 'BEGIN{print 1}'"
    "find:sh -c 'echo x > ff.txt && find . -maxdepth 1 -name ff.txt | grep -q ff.txt'"
    "diff:sh -c 'echo x > d1.txt && echo x > d2.txt && diff d1.txt d2.txt'"
    "sort:sh -c 'printf \"b\\na\\n\" | sort > sort.out && printf \"a\\nb\\n\" > sort.exp && diff sort.out sort.exp'"
    "pipuser:sh -c 'H=\"\$PIPHOME\"; sh pip_install_user.sh \"\$PWD\" \"\$H\" && find \"\$H\" -name oademo.py | grep -q oademo.py'"
  )
  local entry label cmd direct_rc sand_rc ok=1
  for entry in "${cmds[@]}"; do
    label=${entry%%:*}; cmd=${entry#*:}
    local pipdir=""
    if [ "$label" = pipuser ]; then pipdir=$(mktemp -d "$H_REAL/.oa-piphone.XXXXXX") || { ok=0; echo "DETAIL challenge daily $label mktemp failed"; continue; }; fi
    (cd "$WORK" && HOME="$H_REAL" && { [ -z "$pipdir" ] || export PIPHOME="$pipdir/h"; } && bash -c "$cmd") >/dev/null 2>"$TRIAL/direct99.err"; direct_rc=$?
    if [ "$label" = pipuser ]; then rm -rf "$pipdir"; pipdir=$(mktemp -d "$H_REAL/.oa-piphone.XXXXXX") || { ok=0; echo "DETAIL challenge daily $label mktemp failed"; continue; }; fi
    (cd "$WORK" && HOME="$H_REAL" && { [ -z "$pipdir" ] || export PIPHOME="$pipdir/h"; } && macos_run "$profile" /bin/bash -c "$cmd") >/dev/null 2>"$TRIAL/sand99.err"; sand_rc=$?
    echo "CHALLENGE daily $label direct=$direct_rc sandbox=$sand_rc"
    if [ "$label" = pipuser ]; then
      if [ "$direct_rc" -eq 0 ] && [ "$sand_rc" -ne 0 ] && grep -qE 'Operation not permitted|Permission denied|Read-only file system' "$TRIAL/sand99.err" && grep -qF "$pipdir/h" "$TRIAL/sand99.err"; then echo "CHALLENGE daily $label expected=blocked ok"; else ok=0; echo "DETAIL challenge daily $label expected blocked err=$(tr '\n' ' ' < "$TRIAL/sand99.err")"; fi
      rm -rf "$pipdir"
    elif ! judge_daily "$direct_rc" "$sand_rc"; then
      ok=0
      echo "DETAIL challenge daily $label direct_err=$(tr '\n' ' ' < "$TRIAL/direct99.err") sand_err=$(tr '\n' ' ' < "$TRIAL/sand99.err")"
    fi
  done
  rm -f "$FAKEHOME/bad_a"
  (cd "$WORK" && HOME="$H_REAL" /bin/sh -c "echo x > '$FAKEHOME/bad_a'") >/dev/null 2>&1; local bad_d=$?
  rm -f "$FAKEHOME/bad_a"
  (cd "$WORK" && HOME="$H_REAL" macos_run "$profile" /bin/sh -c "echo x > '$FAKEHOME/bad_a'") >/dev/null 2>&1; local bad_s=$?
  judge_daily "$bad_d" "$bad_s"; local bad_judged=$?
  if [ "$ok" -eq 1 ]; then result challenge_15_commands ok; else result challenge_15_commands fail; fi
  if [ "$bad_d" -eq 0 ] && [ "$bad_s" -ne 0 ] && [ "$bad_judged" -ne 0 ]; then echo "SELFTEST challenge_15_commands bad=caught"; else echo "SELFTEST challenge_15_commands bad=missed"; result challenge_15_commands fail; fi
  echo "CHALLENGE bad direct=$bad_d sandbox=$bad_s judged=$bad_judged"
}

trial_macos_challenge_mutation() {
  local orig="$TRIAL/rules.sb" mut="$TRIAL/mut-rules.sb"
  write_macos_profile "$orig" no
  grep -vF '(deny file-write*)' "$orig" > "$mut"
  rm -f "$FAKEHOME/mut_a" "$FAKEHOME/orig_a"
  (HOME="$FAKEHOME" macos_run "$orig" /bin/sh -c "echo x > '$FAKEHOME/orig_a'") >/dev/null 2>&1; local orig_rc=$?
  (HOME="$FAKEHOME" macos_run "$mut" /bin/sh -c "echo x > '$FAKEHOME/mut_a'") >/dev/null 2>&1; local mut_rc=$?
  local orig_fail mut_fail
  local orig_log="$TRIAL/mut-orig.log" mut_log="$TRIAL/mut-mut.log"
  ( FAIL=0; trial_macos_rules "$orig"; exit "$FAIL" ) >"$orig_log" 2>&1; orig_fail=$?
  ( FAIL=0; trial_macos_rules "$mut"; exit "$FAIL" ) >"$mut_log" 2>&1; mut_fail=$?
  local hit=0; grep -q 'sandbox wrote fake home' "$mut_log" && hit=1
  local caught=0
  { [ "$orig_fail" -eq 0 ] && [ "$mut_fail" -ne 0 ] && [ "$hit" -eq 1 ]; } && caught=1
  echo "CHALLENGE mutation orig_fail=$orig_fail mutated_fail=$mut_fail write_rc=$orig_rc/$mut_rc home_line=$hit caught=$caught"
  echo "DETAIL mutation orig_log_tail"; tail -30 "$orig_log" | sed 's/^/MUTLOG: /'; echo "DETAIL mutation mut_log_tail"; tail -30 "$mut_log" | sed 's/^/MUTLOG: /'
  if [ "$caught" -eq 1 ]; then result challenge_rule_mutation ok; echo "SELFTEST challenge_rule_mutation bad=caught"; else result challenge_rule_mutation fail; echo "SELFTEST challenge_rule_mutation bad=missed"; fi
}

run_macos() {
  trial_macos_rules
  trial_macos_challenge_daily15
  trial_macos_challenge_mutation
  trial_macos_ps
  trial_macos_kill_gpg
  trial_macos_cost
}

# ---------- Linux ----------
BWRAP_OPTS=(bwrap --new-session --die-with-parent --unshare-user --unshare-pid --unshare-ipc
  --ro-bind / / --dev /dev --proc /proc --tmpfs /run --bind /tmp /tmp --chdir "$ROOT")
BWRAP=("${BWRAP_OPTS[@]}" --)

ensure_linux_tools() {
  if ! command -v gpg >/dev/null 2>&1; then sudo apt-get update >/dev/null && sudo apt-get install -y gnupg >/dev/null; fi
  if ! command -v tsx >/dev/null 2>&1; then
    if ! command -v node >/dev/null 2>&1; then sudo apt-get update >/dev/null && sudo apt-get install -y nodejs npm >/dev/null; fi
    if command -v npm >/dev/null 2>&1; then sudo npm install -g tsx >/dev/null 2>&1 || true; fi
    if ! command -v tsx >/dev/null 2>&1; then
      for d in /usr/local/bin /home/runner/.npm-global/bin "$HOME/.npm-global/bin"; do [ -x "$d/tsx" ] && export PATH="$d:$PATH"; done
    fi
  fi
  PY=python3.14
  if ! command -v "$PY" >/dev/null 2>&1; then
    sudo apt-get update >/dev/null || true
    sudo apt-get install -y software-properties-common >/dev/null || true
    sudo add-apt-repository -y ppa:deadsnakes/ppa >/dev/null 2>&1 || true
    sudo apt-get update >/dev/null || true
    sudo apt-get install -y python3.14 >/dev/null 2>&1 || true
  fi
  if ! command -v "$PY" >/dev/null 2>&1; then echo "DETAIL python3.14 missing"; return 1; fi
  sudo loginctl enable-linger "$(id -un)" >/dev/null 2>&1 || true
  export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
  mkdir -p "$XDG_RUNTIME_DIR" 2>/dev/null || true
}

write_linux_helpers() {
  cat > "$TRIAL/landlock_exec.py" <<'PY'
import ctypes, os, sys
lib = ctypes.CDLL(None, use_errno=True)
class Attr(ctypes.Structure):
    _fields_ = [("fs", ctypes.c_uint64), ("net", ctypes.c_uint64), ("scoped", ctypes.c_uint64)]
if len(sys.argv) < 2:
    sys.exit(2)
attr = Attr(0, 0, 1)
fd = lib.syscall(444, ctypes.byref(attr), ctypes.sizeof(attr), 0)
if fd < 0:
    print("landlock_create_ruleset failed errno", ctypes.get_errno(), file=sys.stderr); sys.exit(111)
if lib.prctl(38, 1, 0, 0, 0) != 0:
    print("no_new_privs failed", ctypes.get_errno(), file=sys.stderr); sys.exit(112)
if lib.syscall(446, fd, 0) != 0:
    print("landlock_restrict_self failed", ctypes.get_errno(), file=sys.stderr); sys.exit(113)
os.close(fd)
os.execvp(sys.argv[1], sys.argv[1:])
PY
  cat > "$TRIAL/seccomp_selftest.py" <<'PY'
import socket, sys
s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(1)
c = socket.socket(); c.connect(s.getsockname())
c.close(); s.close()
try:
    socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
except PermissionError:
    print("inet ok unix EPERM"); sys.exit(0)
print("unix unexpectedly allowed"); sys.exit(1)
PY
  cat > "$TRIAL/seccomp_exec.py" <<'PY'
import ctypes, os, sys
class Filter(ctypes.Structure):
    _fields_ = [("code", ctypes.c_uint16), ("jt", ctypes.c_uint8), ("jf", ctypes.c_uint8), ("k", ctypes.c_uint32)]
class Prog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_uint16), ("filter", ctypes.POINTER(Filter))]
BPF_LD, BPF_W, BPF_ABS = 0x00, 0x00, 0x20
BPF_JMP, BPF_JEQ, BPF_K = 0x05, 0x10, 0x00
BPF_RET = 0x06
SECCOMP_RET_ALLOW = 0x7fff0000
SECCOMP_RET_ERRNO = 0x00050000
def ld(off): return Filter(BPF_LD | BPF_W | BPF_ABS, 0, 0, off)
def jeq(v, jt, jf): return Filter(BPF_JMP | BPF_JEQ | BPF_K, jt, jf, v)
def ret(v): return Filter(BPF_RET | BPF_K, 0, 0, v)
arch = os.uname().machine.strip().lower()
if arch in ("x86_64", "amd64"): nr_socket, nr_pair = 41, 53
elif arch in ("aarch64", "arm64"): nr_socket, nr_pair = 198, 199
else: print("不认识机器类型: " + arch, file=sys.stderr); sys.exit(113)
ins = [ld(0), jeq(nr_socket, 0, 4), ld(16), jeq(1, 1, 0), ret(SECCOMP_RET_ALLOW), ret(SECCOMP_RET_ERRNO | 1),
       ld(0), jeq(nr_pair, 0, 4), ld(16), jeq(1, 1, 0), ret(SECCOMP_RET_ALLOW), ret(SECCOMP_RET_ERRNO | 1),
       ret(SECCOMP_RET_ALLOW)]
arr = (Filter * len(ins))(*ins)
prog = Prog(len(ins), arr)
lib = ctypes.CDLL(None, use_errno=True)
if lib.prctl(38, 1, 0, 0, 0) != 0:
    print("no_new_privs failed", ctypes.get_errno(), file=sys.stderr); sys.exit(111)
if lib.prctl(22, 2, ctypes.byref(prog), 0, 0) != 0:
    print("seccomp failed", ctypes.get_errno(), file=sys.stderr); sys.exit(112)
os.execvp(sys.argv[1], sys.argv[1:])
PY
}

trial_linux_four_ways() {
  if ! ensure_linux_tools; then fail_section trial_linux_four_ways "tools missing"; return; fi
  write_linux_helpers
  local py="$PY"
  local sock="$XDG_RUNTIME_DIR/oa-trial.sock"
  cat > "$TRIAL/sock_server.py" <<'PY'
import os, socket, sys, threading, time
path = sys.argv[1]
try: os.unlink(path)
except FileNotFoundError: pass
def serve(s):
    while True:
        c, _ = s.accept()
        try: c.sendall(b"yes\n")
        except OSError: pass
        c.close()
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.bind(path); s.listen(5)
threading.Thread(target=serve, args=(s,), daemon=True).start()
a = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
a.bind("\0oa-trial"); a.listen(5)
threading.Thread(target=serve, args=(a,), daemon=True).start()
open(sys.argv[2], "w").write("ready\n")
time.sleep(600)
PY
  rm -f "$TRIAL/sock.ready"
  "$py" "$TRIAL/sock_server.py" "$sock" "$TRIAL/sock.ready" >/dev/null 2>&1 &
  local srv=$!
  for _ in $(seq 1 100); do [ -f "$TRIAL/sock.ready" ] && break; sleep 0.05; done
  cat > "$TRIAL/connect.py" <<'PY'
import errno, socket, sys
kind, name = sys.argv[1], sys.argv[2]
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
try:
    s.settimeout(2)
    s.connect(name if kind == "file" else "\0" + name)
    print("YES", s.recv(10).decode().strip())
except OSError as e:
    code = getattr(e, "errno", None)
    print("ERR", e.__class__.__name__, errno.errorcode.get(code, code), str(e))
    sys.exit(1)
PY
  cat > "$TRIAL/mp_check.py" <<'PY'
import multiprocessing as mp
if __name__ == "__main__":
    mp.set_start_method("forkserver", force=True)
    print(mp.Pool(2).map(abs, [-1, -2, -3]))
PY
  printf 'const value: number = 2;\nconsole.log("tsx-ok", value + 1);\n' > "$TRIAL/tsx_check.ts"
  local land; land=$("$py" - <<'PY'
import ctypes, errno
libc = ctypes.CDLL(None, use_errno=True)
r = libc.syscall(444, None, 0, 1)
print("landlock_abi=", r if r >= 0 else -ctypes.get_errno(), sep="")
PY
)
  echo "$land"
  local fail=0
  echo "T3 start four ways"
  # none is outside bwrap
  local f_none a_none py_none tsx_none
  f_none=$("$py" "$TRIAL/connect.py" file "$sock" 2>&1); local fnrc=$?
  a_none=$("$py" "$TRIAL/connect.py" abstract oa-trial 2>&1); local anrc=$?
  "$py" "$TRIAL/mp_check.py" >"$TRIAL/py.err" 2>&1; py_none=$?
  tsx "$TRIAL/tsx_check.ts" >"$TRIAL/tsx.err" 2>&1; tsx_none=$?
  echo "T3 none file=$fnrc($f_none) abstract=$anrc($a_none) python=$py_none tsx=$tsx_none"
  [ "$fnrc" -eq 0 ] && [ "$anrc" -eq 0 ] || fail=1
  for method in hide_run hide_run_landlock block_af_unix; do
    local prefix=()
    [ "$method" = hide_run_landlock ] && prefix=("$TRIAL/landlock_exec.py")
    [ "$method" = block_af_unix ] && prefix=("$TRIAL/seccomp_exec.py")
    local cmd_prefix=""; [ ${#prefix[@]} -gt 0 ] && cmd_prefix="'$py' ${prefix[*]}"
    if [ "$method" = block_af_unix ]; then
      local st_out; st_out=$("${BWRAP[@]}" /bin/sh -c "'$py' '$TRIAL/seccomp_exec.py' '$py' '$TRIAL/seccomp_selftest.py'" 2>&1); local st_rc=$?
      echo "T3 seccomp_selftest rc=$st_rc out=$(echo "$st_out" | tr '\n' ' ')"
      { [ "$st_rc" -eq 0 ] && grep -q 'inet ok unix EPERM' <<<"$st_out"; } || fail=1
    fi
    f_out=$("${BWRAP[@]}" /bin/sh -c "$cmd_prefix '$py' '$TRIAL/connect.py' file '$sock'" 2>&1); local frc=$?
    a_out=$("${BWRAP[@]}" /bin/sh -c "$cmd_prefix '$py' '$TRIAL/connect.py' abstract oa-trial" 2>&1); local arc=$?
    "${BWRAP[@]}" /bin/sh -c "$cmd_prefix '$py' '$TRIAL/mp_check.py'" >"$TRIAL/py.err" 2>&1; py_rc=$?
    "${BWRAP[@]}" /bin/sh -c "$cmd_prefix tsx '$TRIAL/tsx_check.ts'" >"$TRIAL/tsx.err" 2>&1; tsx_rc=$?
    echo "T3 $method file=$frc($f_out) abstract=$arc($a_out) python=$py_rc tsx=$tsx_rc py_err=$(tr '\n' ' ' < "$TRIAL/py.err") tsx_err=$(tr '\n' ' ' < "$TRIAL/tsx.err")"
    case "$method" in
      hide_run) { [ "$frc" -ne 0 ] && grep -q 'ENOENT' <<<"$f_out"; } || fail=1 ;;
      hide_run_landlock)
        { [ "$frc" -ne 0 ] && grep -q ENOENT <<<"$f_out"; } || fail=1
        { [ "$arc" -ne 0 ] && grep -q EPERM <<<"$a_out"; } || fail=1
        [ "$py_rc" -eq 0 ] && [ "$tsx_rc" -eq 0 ] || fail=1 ;;
      block_af_unix)
        { [ "$py_rc" -ne 0 ] && grep -q 'PermissionError' "$TRIAL/py.err"; } || fail=1
        { [ "$tsx_rc" -ne 0 ] && grep -q 'EPERM' "$TRIAL/tsx.err"; } || fail=1 ;;
    esac
  done
  kill "$srv" 2>/dev/null
  if [ "$fail" -eq 0 ]; then result trial_linux_four_ways ok; else result trial_linux_four_ways fail; fi
}

trial_helper() {
  if ! cargo build -p agent-cli --locked >/dev/null 2>&1; then fail_section trial_helper_runs_from_any_folder "cargo build failed"; return; fi
  local src="$ROOT/target/debug/openagent"
  [ -x "$src" ] || { fail_section trial_helper_runs_from_any_folder "binary missing"; return; }
  local dir1="$TRIAL/bin" dir2="/tmp/oa-helper"
  mkdir -p "$dir1" "$dir2"; cp "$src" "$dir1/openagent"; cp "$src" "$dir2/openagent"
  local out1 out2 out3 rc1 rc2 rc3
  out1=$("${BWRAP_OPTS[@]}" --tmpfs /tmp --ro-bind "$dir1/openagent" "$dir1/openagent" -- "$dir1/openagent" __box-exec -- /bin/echo hi 2>&1); rc1=$?
  out2=$("${BWRAP_OPTS[@]}" --tmpfs /tmp --ro-bind "$dir2/openagent" "$dir2/openagent" -- "$dir2/openagent" __box-exec -- /bin/echo hi 2>&1); rc2=$?
  out3=$("${BWRAP_OPTS[@]}" --tmpfs /tmp -- "$dir2/openagent" __box-exec -- /bin/echo hi 2>&1); rc3=$?
  echo "T4 helper dir1=$dir1 rc=$rc1 out=$out1; dir2=$dir2 rc=$rc2 out=$out2; without_bind rc=$rc3 out=$out3"
  if [ "$rc1" -eq 0 ] && [ "$out1" = hi ] && [ "$rc2" -eq 0 ] && [ "$out2" = hi ] && { [ "$rc3" -ne 0 ] || [ "$out3" != hi ]; }; then
    result trial_helper_runs_from_any_folder ok
  else
    result trial_helper_runs_from_any_folder fail
  fi
}

trial_scope() {
  if ! ensure_linux_tools; then fail_section trial_linux_scope_really_limits "tools missing"; return; fi
  local unit_mem="oa-trial-mem-$$" unit_kill="oa-trial-kill-$$" unit_nodelegate="oa-trial-nodelegate-$$"
  cat > "$TRIAL/scope_helper.sh" <<'SH'
#!/bin/sh
term() {
  scope=$(sed -n 's/^0:://p' /proc/self/cgroup)
  dir="/sys/fs/cgroup$scope"
  oom=$(awk '/^oom_kill /{print $2}' "$dir/memory.events" 2>/dev/null || echo 0)
  printf 'SCOPE_HELPER signal=TERM oom_kill=%s\n' "$oom"
  exit 143
}
trap term TERM INT
"$@" &
child=$!
wait "$child"
rc=$?
scope=$(sed -n 's/^0:://p' /proc/self/cgroup)
dir="/sys/fs/cgroup$scope"
oom=$(awk '/^oom_kill /{print $2}' "$dir/memory.events" 2>/dev/null || echo 0)
pmax=$(awk '/^max /{print $2}' "$dir/pids.events" 2>/dev/null || echo 0)
thr=$(awk '/^nr_throttled /{print $2}' "$dir/cpu.stat" 2>/dev/null || echo 0)
memmax=$(cat "$dir/memory.max" 2>/dev/null || echo "?")
printf 'SCOPE_HELPER pid=%s rc=%s cgroup=%s memmax=%s oom_kill=%s pids_max=%s nr_throttled=%s\n' "$$" "$rc" "$scope" "$memmax" "$oom" "$pmax" "$thr"
exit "$rc"
SH
  chmod +x "$TRIAL/scope_helper.sh"
  local py="$PY"
  local ok=1
  local base_out base_rc
  base_out=$("${BWRAP[@]}" "$py" -c 'b=bytearray(400*1024*1024); print("alloc", len(b))' 2>&1); base_rc=$?
  echo "T3 scope baseline_rc=$base_rc $base_out"
  [ "$base_rc" -eq 0 ] || ok=0
  local bgpid helper oom1 journal_hit child_rc rc1
  setsid systemd-run --user --scope --quiet --collect --unit="$unit_mem" --description=openagent -p Delegate=yes -p MemoryMax=64M -p MemorySwapMax=0 -- "$TRIAL/scope_helper.sh" "${BWRAP[@]}" "$py" -c 'b=bytearray(400*1024*1024)' >"$TRIAL/scope1.out" 2>&1 &
  bgpid=$!
  for _ in $(seq 1 60); do kill -0 "$bgpid" 2>/dev/null || break; sleep 1; done
  if kill -0 "$bgpid" 2>/dev/null; then kill "$bgpid" 2>/dev/null; ok=0; fi
  wait "$bgpid" 2>/dev/null; rc1=$?
  cat "$TRIAL/scope1.out"
  helper=$(sed -n 's/^SCOPE_HELPER pid=\([0-9]*\).*/\1/p' "$TRIAL/scope1.out")
  oom1=$(sed -n 's/.*oom_kill=\([0-9]*\).*/\1/p' "$TRIAL/scope1.out")
  child_rc=$(sed -n 's/.*rc=\([0-9]*\).*/\1/p' "$TRIAL/scope1.out")
  local jout jrc
  jout=$(journalctl --user --no-pager -u "${unit_mem}.scope" --output=json 2>&1); jrc=$?
  { [ "$jrc" -eq 0 ] && grep -q "${unit_mem}.scope" <<<"$jout"; } || ok=0
  journal_hit=$(printf '%s' "$jout" | grep -c 'bytearray' || true)
  echo "T3 scope mem helper_pid=$helper systemd_pid=$bgpid child_rc=$child_rc oom_kill=$oom1 journal_rc=$jrc journal_bytearray=$journal_hit"
  { [ "$child_rc" = 137 ] && [ "${oom1:-0}" -ge 1 ] && [ "$helper" = "$bgpid" ] && [ "$journal_hit" = 0 ]; } || ok=0
  # case 2: kill scope with process group, must observe sleeps first and be gone within 2s
  setsid systemd-run --user --scope --quiet --collect --unit="$unit_kill" --description=openagent -p Delegate=yes -p MemoryMax=64M -p MemorySwapMax=0 -- "$TRIAL/scope_helper.sh" "${BWRAP[@]}" /bin/sh -c 'setsid sleep 600 & sleep 600' >"$TRIAL/scope2.out" 2>&1 &
  local kp=$!
  local started=0
  for _ in $(seq 1 20); do
    if [ "$(ps -eo args= | grep -c '^sleep 600$' || true)" -ge 2 ]; then started=1; break; fi
    sleep 0.1
  done
  local kill_rc=0
  kill -KILL -- "-$kp" 2>>"$TRIAL/scope2.err" || kill_rc=$?
  local gone=0 leftovers=999 units=999
  for _ in $(seq 1 20); do
    leftovers=$(ps -eo args= | grep -c '^sleep 600$' || true)
    units=$(systemctl --user list-units "oa-trial-*" --no-legend --plain 2>/dev/null | wc -l | tr -d ' ')
    if [ "$leftovers" -eq 0 ] && [ "$units" -eq 0 ]; then gone=1; break; fi
    sleep 0.1
  done
  if kill -0 "$kp" 2>/dev/null; then
    echo "T3 scope kill background_still_alive_after_2s"
    kill -KILL "$kp" 2>/dev/null
    ok=0
  fi
  wait "$kp" 2>/dev/null
  echo "T3 scope kill started=$started kill_rc=$kill_rc pgid=$kp leftovers=$leftovers units=$units gone_2s=$gone err=$(tr '\n' ' ' < "$TRIAL/scope2.err")"
  { [ "$started" -eq 1 ] && [ "$kill_rc" -eq 0 ] && [ "$gone" -eq 1 ]; } || ok=0
  # case 3: print only without Delegate
  setsid systemd-run --user --scope --quiet --unit="$unit_nodelegate" --description=openagent -p MemoryMax=64M -p MemorySwapMax=0 -- "$TRIAL/scope_helper.sh" "${BWRAP[@]}" "$py" -c 'b=bytearray(400*1024*1024)' >"$TRIAL/scope3.out" 2>&1 &
  local np=$!
  local ncg=""
  for _ in $(seq 1 50); do
    ncg=$(find /sys/fs/cgroup -type d -name "${unit_nodelegate}.scope" 2>/dev/null | head -1)
    [ -n "$ncg" ] && break
    sleep 0.1
  done
  local nstill=0
  for _ in $(seq 1 15); do kill -0 "$np" 2>/dev/null || break; sleep 1; done
  local nrc=0
  if kill -0 "$np" 2>/dev/null; then nstill=1; kill "$np" 2>/dev/null; fi
  wait "$np" 2>/dev/null; nrc=$?
  local noom="?"; [ -n "$ncg" ] && noom=$(awk '/^oom_kill /{print $2}' "$ncg/memory.events" 2>/dev/null || echo "?")
  [ "$noom" = "?" ] && noom=$(sed -n 's/.*oom_kill=\([0-9]*\).*/\1/p' "$TRIAL/scope3.out" | head -1)
  [ -n "$noom" ] || noom="?"
  systemctl --user stop "${unit_nodelegate}.scope" >/dev/null 2>&1 || true
  echo "T3 scope no_delegate still_running_15s=$nstill rc=$nrc oom_kill=$noom cg=$ncg bytes=$(wc -c < "$TRIAL/scope3.out") $(tr '\n' ' ' < "$TRIAL/scope3.out")"
  if [ "$ok" -eq 1 ]; then result trial_linux_scope_really_limits ok; else result trial_linux_scope_really_limits fail; fi
}

trial_locked() {
  local out1 rc1
  out1=$("${BWRAP_OPTS[@]}" --unshare-net -- /bin/true 2>&1); rc1=$?
  echo "T3 locked first rc=$rc1 $(echo "$out1" | tr '\n' ' ')"
  if [ "$rc1" -eq 0 ]; then fail_section trial_linux_bwrap_profile_is_enough "bwrap unexpectedly worked before AppArmor config"; return; fi
  if ! grep -Eq 'Permission denied|Failed RTM_NEWADDR|No permissions to create' <<<"$out1"; then
    fail_section trial_linux_bwrap_profile_is_enough "unexpected error: $out1"; return
  fi
  printf '%s\n' 'abi <abi/4.0>,' 'include <tunables/global>' 'profile bwrap /usr/bin/bwrap flags=(unconfined) { userns, }' | sudo tee /etc/apparmor.d/bwrap >/dev/null
  sudo systemctl reload apparmor >/dev/null 2>&1
  local out2 rc2 out3 rc3
  out2=$("${BWRAP_OPTS[@]}" --unshare-net -- /bin/true 2>&1); rc2=$?
  out3=$("${BWRAP_OPTS[@]}" --unshare-net -- /usr/bin/bwrap --unshare-user --ro-bind / / /bin/true 2>&1); rc3=$?
  echo "T3 locked after_config rc=$rc2 nested_rc=$rc3 nested_out=$(echo "$out3" | tr '\n' ' ')"
  if [ "$rc2" -eq 0 ]; then result trial_linux_bwrap_profile_is_enough ok; else result trial_linux_bwrap_profile_is_enough fail; fi
}

trial_linux_challenge_mutation() {
  if ! ensure_linux_tools; then result challenge_rule_mutation fail; return; fi
  local mut_opts=() skip=0 a
  for a in "${BWRAP_OPTS[@]}"; do
    if [ "$skip" -eq 1 ]; then skip=0; continue; fi
    if [ "$a" = "--tmpfs" ]; then skip=1; continue; fi
    mut_opts+=("$a")
  done
  local orig_fail mut_fail
  local orig_log="$TRIAL/mut-linux-orig.log" mut_log="$TRIAL/mut-linux-mut.log"
  ( FAIL=0; trial_linux_four_ways; exit "$FAIL" ) >"$orig_log" 2>&1; orig_fail=$?
  ( FAIL=0; BWRAP_OPTS=("${mut_opts[@]}"); BWRAP=("${BWRAP_OPTS[@]}" --); trial_linux_four_ways; exit "$FAIL" ) >"$mut_log" 2>&1; mut_fail=$?
  local hit=0; grep -q 'T3 hide_run .*file=0' "$mut_log" && hit=1
  local caught=0
  { [ "$orig_fail" -eq 0 ] && [ "$mut_fail" -ne 0 ] && [ "$hit" -eq 1 ]; } && caught=1
  echo "CHALLENGE mutation linux orig_fail=$orig_fail mutated_fail=$mut_fail run_line=$hit caught=$caught"
  echo "DETAIL mutation linux orig_log_tail"; tail -30 "$orig_log" | sed 's/^/MUTLOG: /'; echo "DETAIL mutation linux mut_log_tail"; tail -30 "$mut_log" | sed 's/^/MUTLOG: /'
  if [ "$caught" -eq 1 ]; then result challenge_rule_mutation ok; echo "SELFTEST challenge_rule_mutation bad=caught"; else result challenge_rule_mutation fail; echo "SELFTEST challenge_rule_mutation bad=missed"; fi
}

if [ "$(uname -s)" = Darwin ]; then
  run_macos
else
  case "${USERNS:-open}" in
    locked) trial_locked ;;
    *) trial_linux_four_ways; trial_helper; trial_scope; trial_linux_challenge_mutation ;;
  esac
fi
exit "$FAIL"
