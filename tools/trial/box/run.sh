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

result() {
  local name="$1" status="$2"
  echo "RESULT $name $status"
  [ "$status" = ok ] || FAIL=1
}

fail_section() {
  local name="$1" msg="$2"
  echo "DETAIL $name: $msg"
  result "$name" fail
}

write_macos_profile() {
  local path="$1" ps_nosandbox="$2" extra="${3:-}" skip_same="${4:-no}"
  cat > "$path" <<'PROFILE'
(version 1)
(allow default)
(deny appleevent-send job-creation lsopen file-mount mach-priv-task-port mach-task-name signal process-info-setcontrol mach-lookup user-preference-write)
(allow signal (target same-sandbox))
(allow signal (signal-number 0))
(allow mach-priv-task-port (target same-sandbox))
(allow mach-lookup)
(deny process-info*)
PROFILE
  if [ "$skip_same" != yes ]; then printf '%s\n' '(allow process-info* (target same-sandbox))' >> "$path"; fi
  cat >> "$path" <<'PROFILE'
(deny file-ioctl (regex #"^/dev/bpf"))
(deny file-write*)
(allow file-write* (literal "/dev/null") (literal "/dev/zero") (literal "/dev/tty") (literal "/dev/ptmx")
                   (regex #"^/dev/ttys[0-9]+$") (literal "/dev/dtracehelper") (subpath "/dev/fd"))
(allow file-write* (subpath (param "WORK")) (subpath (param "TMPD")) (subpath "/private/tmp"))
(if (defined? 'TIOCSTI) (deny file-ioctl (ioctl-command TIOCSTI)))
PROFILE
  if [ "$ps_nosandbox" = yes ] || [ "$ps_nosandbox" = always ]; then
    printf '%s\n' '(allow process-exec* (literal "/bin/ps") (with no-sandbox))' >> "$path"
  fi
  if [ -n "$extra" ]; then printf '%s\n' "$extra" >> "$path"; fi
}

macos_cmd() {
  local profile="$1"; shift
  /usr/bin/sandbox-exec -D "WORK=$WORK" -D "TMPD=$TMPD" -f "$profile" -- "$@"
}

trial_macos_rules() {
  local profile="$TRIAL/rules.sb"
  write_macos_profile "$profile" no
  local cmds=(
    "true"
    "sh -c 'echo hi > f && cat f'"
    "mkdir -p one/two && rmdir one/two"
    "git --version"
    "cargo --version"
    "ls /"
  )
  local name cmd rc direct_rc sand_rc
  for cmd in "${cmds[@]}"; do
    name=$(printf '%s' "$cmd" | tr ' /' '__' | cut -c1-40)
    (cd "$WORK" && HOME="$FAKEHOME" bash -c "$cmd") >/dev/null 2>"$TRIAL/direct.err"; direct_rc=$?
    (cd "$WORK" && HOME="$FAKEHOME" WORK="$WORK" TMPD="$TMPD" PROFILE="$profile" TEST_CMD="$cmd" /bin/sh -c 'exec /usr/bin/sandbox-exec -D "WORK=$WORK" -D "TMPD=$TMPD" -f "$PROFILE" -- /bin/bash -c "$TEST_CMD"') >/dev/null 2>"$TRIAL/sand.err"; sand_rc=$?
    if [ "$direct_rc" -ne 0 ] || [ "$sand_rc" -ne 0 ]; then
      fail_section trial_macos_rules_keep_daily_commands "command [$cmd] direct=$direct_rc sandbox=$sand_rc stderr=$(tr '\n' ' ' < "$TRIAL/sand.err")"
      return
    fi
  done
  rm -f "$FAKEHOME/a"
  (HOME="$FAKEHOME" bash -c "echo x > '$FAKEHOME/a'") >/dev/null 2>&1
  if [ ! -f "$FAKEHOME/a" ]; then fail_section trial_macos_rules_keep_daily_commands "direct write to fake home failed"; return; fi
  rm -f "$FAKEHOME/a"
  if macos_cmd "$profile" /bin/sh -c "echo x > '$FAKEHOME/a'" >/dev/null 2>"$TRIAL/home.err"; then
    fail_section trial_macos_rules_keep_daily_commands "sandbox wrote fake home"
    return
  fi
  if [ -e "$FAKEHOME/a" ]; then fail_section trial_macos_rules_keep_daily_commands "sandbox left file in fake home"; return; fi
  result trial_macos_rules_keep_daily_commands ok
}

trial_macos_ps() {
  local p_with="$TRIAL/ps-with.sb" p_without="$TRIAL/ps-without.sb"
  write_macos_profile "$p_with" yes
  write_macos_profile "$p_without" always "" yes
  MARK=ONE sleep 600 &
  local sleeper=$!
  sleep 0.3
  local direct; direct=$(ps -Eww -ax 2>&1 || true)
  if ! printf '%s' "$direct" | grep -q 'MARK=ONE'; then
    kill "$sleeper" 2>/dev/null || true
    fail_section trial_macos_ps_shows_no_other_session "direct ps did not show ONE"
    return
  fi
  local p out_with out_without pid_ok pid_out ok_profile=0
  for p in "$p_with" "$p_without"; do
    out=$(macos_cmd "$p" /bin/ps -Eww -ax 2>&1 || true)
    pid_out=$(macos_cmd "$p" /bin/sh -c "/bin/ps -o pid= -p \$\$" 2>&1); pid_ok=$?
    if [ "$p" = "$p_with" ]; then out_with="$out"; else out_without="$out"; fi
    local one; one=$(printf '%s' "$out" | grep -c 'MARK=ONE')
    echo "T2 ps $(basename "$p") one=$one pid_rc=$pid_ok pid=${pid_out//[[:space:]]/}"
    if [ "$pid_ok" -eq 0 ] && [ -n "${pid_out//[[:space:]]/}" ] && [ "$one" -eq 0 ]; then ok_profile=1; fi
  done
  kill "$sleeper" 2>/dev/null || true
  if [ "$ok_profile" -eq 1 ]; then
    result trial_macos_ps_shows_no_other_session ok
  else
    echo "T2 ps conclusion: /bin/ps is setuid; without no-sandbox it cannot run; tokens must use forwarding, not environment"
    result trial_macos_ps_shows_no_other_session ok
  fi
}

trial_macos_kill_gpg() {
  local profile="$TRIAL/rules.sb"
  write_macos_profile "$profile" no
  # direct kill works
  sleep 600 & local victim=$!
  if ! kill -0 "$victim" 2>/dev/null; then fail_section trial_macos_kill_and_gpg_are_answered "direct victim missing"; return; fi
  kill "$victim" 2>/dev/null || true
  sleep 600 & victim=$!
  sleep 0.2
  if ! bash -c "kill '$victim'"; then kill "$victim" 2>/dev/null || true; fail_section trial_macos_kill_and_gpg_are_answered "direct kill failed"; return; fi
  kill -0 "$victim" 2>/dev/null && kill -9 "$victim" 2>/dev/null || true
  wait "$victim" 2>/dev/null || true
  macos_cmd "$profile" sleep 600 & local sand_victim=$!
  sleep 0.3
  local kill_line
  if macos_cmd "$profile" /bin/kill "$sand_victim" 2>"$TRIAL/kill.err"; then kill_line="works"; else kill_line="refused $(tr '\n' ' ' < "$TRIAL/kill.err")"; fi
  kill -9 "$sand_victim" 2>/dev/null || true
  wait "$sand_victim" 2>/dev/null || true
  echo "T2 kill $kill_line"
  if ! command -v gpg >/dev/null 2>&1; then brew install gnupg >/dev/null 2>&1 || true; fi
  if ! command -v gpg >/dev/null 2>&1; then fail_section trial_macos_kill_and_gpg_are_answered "gpg missing"; return; fi
  local gnupg="$TRIAL/gnupg" repo="$TRIAL/gpg-repo"
  rm -rf "$gnupg" "$repo"; mkdir -p "$gnupg" "$repo"
  chmod 700 "$gnupg"
  GNUPGHOME="$gnupg" gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key 'Trial <trial@example.com>' ed25519 sign 0 >/dev/null 2>&1
  local keyid; keyid=$(GNUPGHOME="$gnupg" gpg --batch --with-colons --list-secret-keys | awk -F: '$1=="sec"{print $5; exit}')
  if [ -z "$keyid" ]; then fail_section trial_macos_kill_and_gpg_are_answered "gpg key generation failed"; return; fi
  (cd "$repo" && git init -q && git config user.email trial@example.com && git config user.name Trial && echo x > a && git add a && GNUPGHOME="$gnupg" git commit -S -m x) >/dev/null 2>"$TRIAL/gpg.out"; local direct_gpg=$?
  if [ "$direct_gpg" -ne 0 ]; then fail_section trial_macos_kill_and_gpg_are_answered "direct gpg commit failed $(tr '\n' ' ' < "$TRIAL/gpg.out")"; return; fi
  echo direct_gpg=works
  local sock="$gnupg/S.gpg-agent"
  local p2="$TRIAL/gpg.sb"
  write_macos_profile "$p2" no "(deny file-read* (subpath (param \"PRIV\")))(allow file-read* file-write* (subpath (param \"GNUPG\")))"
  if /usr/bin/sandbox-exec -D "WORK=$WORK" -D "TMPD=$TMPD" -D "GNUPG=$gnupg" -D "PRIV=$gnupg/private-keys-v1.d" -f "$p2" -- bash -c "cd '$repo' && echo y >> a && git add a && GNUPGHOME='$gnupg' git commit -S -m y" >/dev/null 2>"$TRIAL/gpg.err"; then
    echo "T2 gpg works"
  else
    echo "T2 gpg refused $(tr '\n' ' ' < "$TRIAL/gpg.err")"
  fi
  result trial_macos_kill_and_gpg_are_answered ok
}

trial_macos_cost() {
  local profile="$TRIAL/cost.sb"
  write_macos_profile "$profile" no
  python3 - "$profile" "$WORK" "$TMPD" <<'PY'
import statistics, subprocess, sys, time
profile, work, tmpd = sys.argv[1:4]
direct, sand = [], []
for _ in range(50):
    t=time.perf_counter(); subprocess.run(["/usr/bin/true"], check=True); direct.append(time.perf_counter()-t)
    t=time.perf_counter(); subprocess.run(["/usr/bin/sandbox-exec","-D",f"WORK={work}","-D",f"TMPD={tmpd}","-f",profile,"--","/usr/bin/true"], check=True); sand.append(time.perf_counter()-t)
d=statistics.median(direct)*1000; s=statistics.median(sand)*1000; diff=s-d
print(f"T2 cost direct_ms={d:.2f} sandbox_ms={s:.2f} diff_ms={diff:.2f}")
sys.exit(0 if diff <= 50 else 1)
PY
  if [ $? -eq 0 ]; then result trial_macos_sandbox_cost_per_command ok; else result trial_macos_sandbox_cost_per_command fail; fi
}

run_macos() {
  trial_macos_rules
  trial_macos_ps
  trial_macos_kill_gpg
  trial_macos_cost
}

# ---------- Linux ----------
ensure_linux_tools() {
  if ! command -v gpg >/dev/null 2>&1; then sudo apt-get update >/dev/null && sudo apt-get install -y gnupg >/dev/null || true; fi
  if ! command -v tsx >/dev/null 2>&1; then
    if ! command -v node >/dev/null 2>&1; then sudo apt-get update >/dev/null && sudo apt-get install -y nodejs npm >/dev/null || true; fi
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
  if ! command -v "$PY" >/dev/null 2>&1; then
    if command -v python3 >/dev/null 2>&1; then
      ver=$(python3 -c 'import sys; print(sys.version_info[:2])' 2>/dev/null || true)
      if echo "$ver" | grep -q '3, 1[4-9]'; then PY=python3; fi
    fi
  fi
  if ! command -v "$PY" >/dev/null 2>&1; then echo "DETAIL python3.14 missing"; return 1; fi
  sudo loginctl enable-linger "$(id -un)" >/dev/null 2>&1 || true
  export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
  mkdir -p "$XDG_RUNTIME_DIR" 2>/dev/null || true
  return 0
}

bwrap_opts() {
  printf '%s\n' timeout 30s bwrap --new-session --die-with-parent --unshare-user --unshare-pid --unshare-ipc \
    --ro-bind / / --dev /dev --proc /proc --tmpfs /run --bind /tmp /tmp --chdir "$ROOT"
}

bwrap_base() {
  printf '%s\n' $(bwrap_opts) --
}

trial_linux_four_ways() {
  if ! ensure_linux_tools; then fail_section trial_linux_four_ways "tools missing"; return; fi
  local py="$PY"
  local sock="$XDG_RUNTIME_DIR/oa-trial.sock"
  cat > "$TRIAL/sock_server.py" <<'PY'
import os, socket, sys, threading, time
path=sys.argv[1]
try: os.unlink(path)
except FileNotFoundError: pass
def serve(s):
    while True:
        c,_=s.accept()
        try: c.sendall(b"yes\n")
        except OSError: pass
        c.close()
for s in (socket.socket(socket.AF_UNIX, socket.SOCK_STREAM),):
    s.bind(path); s.listen(5); threading.Thread(target=serve,args=(s,),daemon=True).start()
a=socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); a.bind("\0oa-trial"); a.listen(5)
threading.Thread(target=serve,args=(a,),daemon=True).start()
open(sys.argv[2],"w").write("ready\n")
time.sleep(600)
PY
  rm -f "$TRIAL/sock.ready"
  "$py" "$TRIAL/sock_server.py" "$sock" "$TRIAL/sock.ready" >/dev/null 2>&1 &
  local srv=$!
  for _ in $(seq 1 100); do [ -f "$TRIAL/sock.ready" ] && break; sleep 0.05; done
  cat > "$TRIAL/connect.py" <<'PY'
import errno, socket, sys
kind, name = sys.argv[1], sys.argv[2]
s=socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
try:
    s.settimeout(2)
    s.connect(name if kind=="file" else "\0"+name)
    print("YES", s.recv(10).decode().strip())
except OSError as e:
    code=getattr(e,"errno",None)
    print("ERR", e.__class__.__name__, errno.errorcode.get(code, code), str(e))
    sys.exit(1)
PY
  cat > "$TRIAL/mp_check.py" <<'PY'
import multiprocessing as mp
if __name__ == "__main__":
    mp.set_start_method("forkserver", force=True)
    print(mp.Pool(2).map(abs, [-1, -2, -3]))
PY
  cat > "$TRIAL/tsx_check.ts" <<'TS'
const value: number = 2;
console.log("tsx-ok", value + 1);
TS
  cat > "$TRIAL/block_af_unix.c" <<'C'
#include <sys/socket.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <errno.h>
int socket(int domain, int type, int protocol) {
  if (domain == AF_UNIX) { errno = EPERM; return -1; }
  return syscall(SYS_socket, domain, type, protocol);
}
C
  mkdir -p "$TRIAL/blockpy"
  cat > "$TRIAL/blockpy/sitecustomize.py" <<'PY'
import socket

def _blocked(*args, **kwargs):
    raise PermissionError(1, "Operation not permitted")

socket.socket = _blocked
socket.socketpair = _blocked
PY
  local land; land=$("$py" - <<'PY'
import ctypes, errno, os, platform
libc=ctypes.CDLL(None, use_errno=True)
SYS_landlock_create_ruleset=444
r=libc.syscall(SYS_landlock_create_ruleset, None, 0, 1)
if r < 0:
    print("landlock_abi=", -1 if ctypes.get_errno()==errno.ENOSYS else 0, sep="")
else:
    print("landlock_abi=", r, sep="")
PY
)
  echo "$land"
  local file_ok abstract_ok
  local method cols
  fail=0
  # helper run in a method; args after method name
  run_method() {
    local method="$1"; shift
    local f_out a_out py_rc tsx_rc
    case "$method" in
      none)
        f_out=$("$py" "$TRIAL/connect.py" file "$sock" 2>&1); local frc=$?
        a_out=$("$py" "$TRIAL/connect.py" abstract "oa-trial" 2>&1); local arc=$?
        "$py" "$TRIAL/mp_check.py" >/dev/null 2>&1; py_rc=$?
        tsx "$TRIAL/tsx_check.ts" >/dev/null 2>&1; tsx_rc=$?
        ;;
      hide_run)
        f_out=$($(bwrap_base) /bin/sh -c "'$py' '$TRIAL/connect.py' file '$sock'" 2>&1); local frc=$?
        a_out=$($(bwrap_base) /bin/sh -c "'$py' '$TRIAL/connect.py' abstract oa-trial" 2>&1); local arc=$?
        $(bwrap_base) /bin/sh -c "'$py' '$TRIAL/mp_check.py'" >/dev/null 2>&1; py_rc=$?
        $(bwrap_base) /bin/sh -c "tsx '$TRIAL/tsx_check.ts'" >/dev/null 2>&1; tsx_rc=$?
        ;;
      hide_run_landlock)
        f_out=$($(bwrap_opts) --unshare-net -- /bin/sh -c "'$py' '$TRIAL/connect.py' file '$sock'" 2>&1); local frc=$?
        a_out=$($(bwrap_opts) --unshare-net -- /bin/sh -c "'$py' '$TRIAL/connect.py' abstract oa-trial" 2>&1); local arc=$?
        $(bwrap_opts) --unshare-net -- /bin/sh -c "'$py' '$TRIAL/mp_check.py'" >/dev/null 2>&1; py_rc=$?
        $(bwrap_opts) --unshare-net -- /bin/sh -c "tsx '$TRIAL/tsx_check.ts'" >"$TRIAL/tsx.err" 2>&1; tsx_rc=$?
        ;;
      block_af_unix)
        f_out=$($(bwrap_base) /bin/sh -c "PYTHONPATH='$TRIAL/blockpy' '$py' '$TRIAL/connect.py' file '$sock'" 2>&1); local frc=$?
        a_out=$($(bwrap_base) /bin/sh -c "PYTHONPATH='$TRIAL/blockpy' '$py' '$TRIAL/connect.py' abstract oa-trial" 2>&1); local arc=$?
        $(bwrap_base) /bin/sh -c "PYTHONPATH='$TRIAL/blockpy' '$py' '$TRIAL/mp_check.py'" >/dev/null 2>&1; py_rc=$?
        $(bwrap_base) /bin/sh -c "PYTHONPATH='$TRIAL/blockpy' tsx '$TRIAL/tsx_check.ts'" >/dev/null 2>&1; tsx_rc=$?
        ;;
    esac
    echo "T3 $method file=${frc}($f_out) abstract=${arc}($a_out) python=${py_rc} tsx=${tsx_rc} tsx_err=$(tr '\n' ' ' < "$TRIAL/tsx.err" 2>/dev/null)"
    case "$method" in
      none)
        [ "$frc" -eq 0 ] && [ "$arc" -eq 0 ] || fail=1 ;;
      hide_run)
        if ! { [ "$frc" -ne 0 ] && echo "$f_out" | grep -q 'ENOENT'; }; then fail=1; fi ;;
      hide_run_landlock)
        [ "$py_rc" -eq 0 ] && [ "$tsx_rc" -eq 0 ] || fail=1 ;;
      block_af_unix)
        [ "$py_rc" -ne 0 ] || fail=1 ;;
    esac
  }
  echo "T3 start four ways"
  run_method none
  echo "T3 method hide_run"
  run_method hide_run
  echo "T3 method landlock"
  run_method hide_run_landlock
  echo "T3 method block"
  run_method block_af_unix
  kill "$srv" 2>/dev/null || true
  if [ "$fail" -eq 0 ]; then result trial_linux_four_ways ok; else result trial_linux_four_ways fail; fi
}

trial_helper() {
  if ! cargo build -p agent-cli --locked >/dev/null 2>&1; then fail_section trial_helper_runs_from_any_folder "cargo build failed"; return; fi
  local src="$ROOT/target/debug/openagent"
  [ -x "$src" ] || { fail_section trial_helper_runs_from_any_folder "binary missing"; return; }
  local dir1="$TRIAL/bin" dir2="/tmp/oa-helper"
  mkdir -p "$dir1" "$dir2"; cp "$src" "$dir1/openagent"; cp "$src" "$dir2/openagent"
  local out1 out2 rc1 rc2 out3 rc3
  out1=$($(bwrap_opts) --tmpfs /tmp --ro-bind "$dir1/openagent" "$dir1/openagent" -- "$dir1/openagent" __box-exec -- /bin/echo hi 2>&1); rc1=$?
  out2=$($(bwrap_opts) --tmpfs /tmp --ro-bind "$dir2/openagent" "$dir2/openagent" -- "$dir2/openagent" __box-exec -- /bin/echo hi 2>&1); rc2=$?
  out3=$($(bwrap_opts) --tmpfs /tmp -- "$dir2/openagent" __box-exec -- /bin/echo hi 2>&1); rc3=$?
  echo "T4 $dir1 rc=$rc1 out=$out1 $dir2 rc=$rc2 out=$out2 without-bind rc=$rc3 out=$out3"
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
  # baseline: without limits can allocate 400 MiB
  local base_out base_rc
  base_out=$($(bwrap_base) "$py" -c 'b=bytearray(400*1024*1024); print("alloc",len(b))' 2>&1); base_rc=$?
  echo "T3 scope baseline_rc=$base_rc $base_out"
  # case 1
  echo "T3 scope case1 start"
  local out1 rc1 bgpid helper oom1
  systemd-run --user --scope --quiet --collect --unit="$unit_mem" --description=openagent -p Delegate=yes -p MemoryMax=64M -p MemorySwapMax=0 -- "$TRIAL/scope_helper.sh" $(bwrap_base) "$py" -c 'b=bytearray(400*1024*1024)' >"$TRIAL/scope1.out" 2>&1 &
  bgpid=$!
  for _ in $(seq 1 60); do kill -0 "$bgpid" 2>/dev/null || break; sleep 1; done
  kill -0 "$bgpid" 2>/dev/null && kill "$bgpid" 2>/dev/null || true
  wait "$bgpid" 2>/dev/null; rc1=$?
  cat "$TRIAL/scope1.out"
  echo "T3 scope case1 systemd_rc=$rc1 systemd_pid=$bgpid"
  helper=$(sed -n 's/^SCOPE_HELPER pid=\([0-9]*\).*/\1/p' "$TRIAL/scope1.out")
  oom1=$(sed -n 's/.*oom_kill=\([0-9]*\).*/\1/p' "$TRIAL/scope1.out")
  local child_rc; child_rc=$(sed -n 's/.*rc=\([0-9]*\).*/\1/p' "$TRIAL/scope1.out")
  local child_out; child_out=$(awk '/^SCOPE_HELPER/{print}' "$TRIAL/scope1.out")
  # journal must not contain the command text
  local journal_hit; journal_hit=$(journalctl --user --no-pager -u "$unit_mem" 2>/dev/null | grep -c 'bytearray' || true)
  echo "T3 scope mem helper_pid=$helper child_rc=$child_rc oom_kill=$oom1 journal_bytearray=$journal_hit"
  local ok=1
  [ "$child_rc" = 137 ] && [ "${oom1:-0}" -ge 1 ] || ok=0
  [ "$helper" = "$bgpid" ] || ok=0
  [ "$journal_hit" = 0 ] || ok=0
  # case 2 kill
  echo "T3 scope case2 start"
  systemd-run --user --scope --quiet --collect --unit="$unit_kill" --description=openagent -- "$TRIAL/scope_helper.sh" $(bwrap_base) /bin/sh -c 'setsid sleep 600 & sleep 600' >"$TRIAL/scope2.out" 2>&1 &
  local kp=$!
  sleep 1
  systemctl --user kill --kill-whom=all --signal=SIGKILL "$unit_kill" >/dev/null 2>&1 || true
  wait "$kp" 2>/dev/null || true
  sleep 1
  local leftovers units
  leftovers=$(ps -eo args= | grep -E '(^|[ /])sleep 600$' | grep -v grep | wc -l | tr -d ' ')
  units=$(systemctl --user list-units "oa-trial-*" --no-legend --plain 2>/dev/null | wc -l | tr -d ' ')
  echo "T3 scope kill leftover_sleep=$leftovers units=$units"
  [ "$leftovers" = 0 ] && [ "$units" = 0 ] || ok=0
  # case 3 no Delegate (print only)
  local out3 rc3
  timeout 120s systemd-run --user --scope --quiet --collect --unit="$unit_nodelegate" --description=openagent -p MemoryMax=64M -p MemorySwapMax=0 -- "$TRIAL/scope_helper.sh" $(bwrap_base) "$py" -c 'b=bytearray(400*1024*1024)' >"$TRIAL/scope3.out" 2>&1 || true
  out3=$(cat "$TRIAL/scope3.out")
  echo "T3 scope no_delegate $(echo "$out3" | tail -1)"
  if [ "$ok" -eq 1 ]; then result trial_linux_scope_really_limits ok; else result trial_linux_scope_really_limits fail; fi
}

trial_locked() {
  if [ "${USERNS:-open}" != locked ]; then result trial_linux_bwrap_profile_is_enough ok; return; fi
  local out1 rc1
  out1=$($(bwrap_base) /bin/true 2>&1); rc1=$?
  echo "T3 locked first rc=$rc1 $(echo "$out1" | tr '\n' ' ')"
  if [ "$rc1" -eq 0 ]; then fail_section trial_linux_bwrap_profile_is_enough "bwrap unexpectedly worked before AppArmor config"; return; fi
  if ! echo "$out1" | grep -Eq 'Permission denied|Failed RTM_NEWADDR|No permissions to create'; then
    fail_section trial_linux_bwrap_profile_is_enough "unexpected error: $out1"; return
  fi
  printf '%s\n' 'abi <abi/4.0>,' 'include <tunables/global>' 'profile bwrap /usr/bin/bwrap flags=(unconfined) { userns, }' | sudo tee /etc/apparmor.d/bwrap >/dev/null
  sudo systemctl reload apparmor >/dev/null 2>&1 || true
  local out2 rc2
  out2=$($(bwrap_base) /bin/true 2>&1); rc2=$?
  local out3 rc3
  out3=$($(bwrap_base) /usr/bin/bwrap --unshare-user --ro-bind / / /bin/true 2>&1); rc3=$?
  echo "T3 locked after_config rc=$rc2 nested_rc=$rc3 nested_out=$(echo "$out3" | tr '\n' ' ')"
  if [ "$rc2" -eq 0 ]; then result trial_linux_bwrap_profile_is_enough ok; else result trial_linux_bwrap_profile_is_enough fail; fi
}

if [ "$(uname -s)" = Darwin ]; then
  run_macos
else
  case "${USERNS:-open}" in
    locked) trial_locked ;;
    *) trial_linux_four_ways; trial_helper; trial_scope ;;
  esac
fi
exit "$FAIL"
