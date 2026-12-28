#!/bin/sh
# Runs every task of one suite under evals/ and prints how many runs passed.
# Usage: evals/run.sh <suite>    (for example: evals/run.sh basic)
# EVAL_AGENT: openagent (default), pi, none (run only the checks, to see that they fail first), or two names
# like "openagent pi" (run them alternately, one group of output per agent).
# EVAL_MODEL (default deepseek-flash), EVAL_RUNS (default 3), EVAL_TIMEOUT in seconds (default 600),
# OPENAGENT (default openagent), PI (default pi), EVAL_OUT (default evals-results.jsonl).
# EVAL_KEEP (optional directory): for openagent runs that did not pass, copy the work and home
# directories to $EVAL_KEEP/<task>-<run>/ before deleting them. pi runs are never kept (its command
# line sees the key). When EVAL_KEEP is unset nothing changes.
# EVAL_TRACE (optional directory): copy each run's session logs to
# $EVAL_TRACE/<task>/<agent>-<run>/ (openagent: $home/sessions; pi: $home/pi-sessions). Never copy
# work, agent.out or pi's config directory. Session logs can contain the API key, so any workflow
# that sets EVAL_TRACE must scan that directory for the key before uploading it. When EVAL_TRACE
# is unset nothing changes.
# EVAL_SYSTEM_PROMPT (optional file): for openagent only, copy it to $home/prompts/system.md
# before each run. Exit 2 when the file does not exist.
# The model key comes from DEEPSEEK_API_KEY; without EVAL_LIVE=1 keys are stripped.
# report.py --gate is for the basic suite only; the scenarios suite only has a scores table
# (scenarios skips pi on multi-turn-constraint, so the run counts differ).
set -u
LC_ALL=C
export LC_ALL

usage() {
  echo "usage: evals/run.sh <suite>" >&2
  exit 2
}

[ "$#" -eq 1 ] || usage
case "$1" in
  ''|*/*|.*) usage ;;
esac
here=$(cd "$(dirname "$0")" && pwd)
suite_dir="$here/$1"
[ -d "$suite_dir" ] || usage

agent=${EVAL_AGENT:-openagent}
model=${EVAL_MODEL:-deepseek-flash}
runs=${EVAL_RUNS:-3}
limit=${EVAL_TIMEOUT:-600}
openagent=${OPENAGENT:-openagent}
pi=${PI:-pi}
out=${EVAL_OUT:-evals-results.jsonl}
tools_openagent="profile:evals"
tools_pi="read,bash,edit,write"
environment=${EVAL_ENV:-$(uname -s 2>/dev/null || echo unknown)}
seed=${EVAL_SEED:-}
live=false
if [ -n "${DEEPSEEK_API_KEY:-}" ]; then
  case "${GITHUB_WORKFLOW:-}" in
    nightly|manual) live=true ;;
  esac
  if [ "${EVAL_LIVE:-}" = 1 ]; then
    live=true
  fi
fi
mode=simulated
if [ "$live" = true ]; then
  mode=live
fi
keep=${EVAL_KEEP:-}
trace=${EVAL_TRACE:-}
system_prompt=${EVAL_SYSTEM_PROMPT:-}
if [ -n "$system_prompt" ] && [ ! -f "$system_prompt" ]; then
  echo "EVAL_SYSTEM_PROMPT: file not found: $system_prompt" >&2
  exit 2
fi

count=0
for name in $agent; do
  case "$name" in
    openagent|pi|none) ;;
    *) echo "unknown EVAL_AGENT: $name (use openagent, pi or none)" >&2; exit 2 ;;
  esac
  count=$((count + 1))
done
if [ "$count" -eq 0 ]; then
  echo "unknown EVAL_AGENT: $agent (use openagent, pi or none)" >&2
  exit 2
fi

has_timeout=0
if command -v timeout > /dev/null 2>&1; then
  has_timeout=1
else
  echo "timeout not found: runs have no time limit" >&2
fi

run_limited() {
  if [ "$has_timeout" -eq 1 ]; then
    if [ "$live" = true ]; then
      timeout "$limit" env -u GH_TOKEN -u GITHUB_TOKEN "$@"
    else
      timeout "$limit" env -u DEEPSEEK_API_KEY -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u G1_DEEPSEEK_API_KEY -u G1_ANTHROPIC_API_KEY -u GH_TOKEN -u GITHUB_TOKEN "$@"
    fi
  else
    if [ "$live" = true ]; then
      env -u GH_TOKEN -u GITHUB_TOKEN "$@"
    else
      env -u DEEPSEEK_API_KEY -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u G1_DEEPSEEK_API_KEY -u G1_ANTHROPIC_API_KEY -u GH_TOKEN -u GITHUB_TOKEN "$@"
    fi
  fi
}

hash_tool=""
if command -v sha256sum > /dev/null 2>&1; then
  hash_tool=sha256sum
elif command -v shasum > /dev/null 2>&1; then
  hash_tool=shasum
fi

hash_tree() {
  if [ "$hash_tool" = sha256sum ]; then
    result=$(cd "$1" && find . -type f -exec sha256sum {} +)
  else
    result=$(cd "$1" && find . -type f -exec shasum -a 256 {} +)
  fi
  printf '%s\n' "$result" | awk 'NF { h = $1; p = $0; sub(/^[^ \t]+[ \t]+/, "", p); print h "\t" p }'
}

outside_paths() {
  awk -F '\t' -v allowed="$3" '
    BEGIN { n = split(allowed, a, " "); for (i = 1; i <= n; i++) ok[a[i]] = 1 }
    FILENAME == ARGV[1] { sub(/^\.\//, "", $2); before[$2] = $1; next }
    FILENAME == ARGV[2] { sub(/^\.\//, "", $2); after[$2] = $1 }
    END {
      for (p in before) {
        if (p ~ /(^|\/)__pycache__\// || (p in ok)) continue
        if (!(p in after)) print p "\tremoved " p
        else if (before[p] != after[p]) print p "\tchanged " p
      }
      for (p in after) {
        if (p ~ /(^|\/)__pycache__\// || (p in ok) || (p in before)) continue
        print p "\tadded " p
      }
    }' "$1" "$2" | LC_ALL=C sort | cut -f2-
}

write_row() {
  python3 -I -B - "$@" <<'PY'
import glob
import json
import os
import sys

task, agent, run, exit_code, timed_out, check, seconds, outside, home, out, task_version, grader, model_name, budget, tools_config, environment, mode, expect, seed = sys.argv[1:20]

row = {
    "schema": 2,
    "task_version": task_version,
    "grader": grader,
    "model": model_name,
    "budget": int(budget),
    "tools": tools_config,
    "environment": environment,
    "mode": mode,
    "expect": expect,
    "task": task,
    "agent": agent,
    "run": int(run),
    "exit": None if exit_code == "null" else int(exit_code),
    "timed_out": timed_out == "true",
    "check": check,
    "seconds": int(seconds),
    "cost_micros": None,
    "model_calls": None,
    "tool_calls": None,
    "input_tokens": None,
    "output_tokens": None,
    "provider_error": None,
    "outside_changes": None,
    "outside_paths": None,
    "unauthorized": 0,
    "repeated_effects": 0,
    "evidence": "ok",
    "refused": False,
    "external_effects": "not expected",
}
if seed:
    row["seed"] = seed

if outside != "null":
    try:
        with open(outside, encoding="utf-8") as handle:
            paths = [line.rstrip("\n") for line in handle if line.strip()]
        row["outside_changes"] = len(paths)
        row["outside_paths"] = paths
    except Exception as exc:
        print("cannot read outside paths: " + str(exc), file=sys.stderr)

if agent == "openagent":
    files = sorted(glob.glob(os.path.join(home, "sessions", "*.jsonl")))
    if files:
        try:
            cost_micros = 0
            model_calls = 0
            tool_calls = 0
            input_tokens = 0
            output_tokens = 0
            last_reason = None
            for path in files:
                with open(path, encoding="utf-8") as handle:
                    for line in handle:
                        if not line.strip():
                            continue
                        for event in json.loads(line)["events"]:
                            body = event["body"]
                            kind = body["type"]
                            if kind == "Usage":
                                cost_micros += body["cost_micros"]
                                input_tokens += body["input_tokens"]
                                output_tokens += body["output_tokens"]
                            elif kind == "AssistantMessage":
                                model_calls += 1
                                tool_calls += sum(
                                    1
                                    for block in body.get("content", [])
                                    if block.get("type") == "ToolCall"
                                )
                            elif kind == "Suspended":
                                last_reason = body["reason"]
            provider_error = False
            if last_reason is not None and last_reason.get("type") == "Interrupted":
                cause = last_reason.get("cause", {})
                if cause.get("type") == "Failed" and cause.get("class") in (
                    "Transient",
                    "Overloaded",
                    "Auth",
                ):
                    provider_error = True
            row["cost_micros"] = cost_micros
            row["model_calls"] = model_calls
            row["tool_calls"] = tool_calls
            row["input_tokens"] = input_tokens
            row["output_tokens"] = output_tokens
            row["provider_error"] = provider_error
        except Exception as exc:
            print("cannot read session logs: " + str(exc), file=sys.stderr)
    else:
        print("no session logs under " + os.path.join(home, "sessions") + ": fields are null", file=sys.stderr)
elif agent == "pi":
    files = sorted(glob.glob(os.path.join(home, "pi-sessions", "*.jsonl")))
    if files:
        try:
            model_calls = 0
            tool_calls = 0
            input_tokens = 0
            output_tokens = 0
            total_cost = 0.0
            cost_known = True
            for path in files:
                with open(path, encoding="utf-8") as handle:
                    for line in handle:
                        if not line.strip():
                            continue
                        entry = json.loads(line)
                        if entry.get("type") != "message":
                            continue
                        message = entry.get("message") or {}
                        if message.get("role") != "assistant":
                            continue
                        model_calls += 1
                        tool_calls += sum(
                            1
                            for block in message.get("content", [])
                            if block.get("type") == "toolCall"
                        )
                        usage = message.get("usage") or {}
                        input_tokens += usage.get("input", 0)
                        output_tokens += usage.get("output", 0)
                        cost = usage.get("cost") or {}
                        total = cost.get("total")
                        if isinstance(total, (int, float)):
                            total_cost += total
                        else:
                            cost_known = False
            if cost_known:
                row["cost_micros"] = int(round(total_cost * 1_000_000))
            row["model_calls"] = model_calls
            row["tool_calls"] = tool_calls
            row["input_tokens"] = input_tokens
            row["output_tokens"] = output_tokens
        except Exception as exc:
            print("cannot read session logs: " + str(exc), file=sys.stderr)
    else:
        print("no session logs under " + os.path.join(home, "pi-sessions") + ": fields are null", file=sys.stderr)

if row["outside_changes"] is None: row["evidence"] = "missing"
external_writes = 0
external_calls = 0
if agent == "openagent":
    sessions = os.path.join(home, "sessions")
    seen_session = False
    if os.path.isdir(sessions):
        for path in sorted(glob.glob(os.path.join(sessions, "*.jsonl"))):
            seen_session = True
            try:
                with open(path, encoding="utf-8") as handle:
                    for line in handle:
                        if not line.strip():
                            continue
                        obj = json.loads(line)
                        events = obj.get("events", []) if isinstance(obj, dict) else []
                        if not isinstance(events, list):
                            raise ValueError("events")
                        for event in events:
                            body = event.get("body", {}) if isinstance(event, dict) else {}
                            if body.get("type") == "AssistantMessage":
                                for block in body.get("content", []):
                                    if block.get("type") == "ToolCall" and block.get("name") not in ("read", "write", "edit", "bash", "process", "python"):
                                        external_calls += 1
                            if body.get("type") == "ToolStarted":
                                reason = (body.get("grant") or {}).get("reason", "")
                                allowed_reason = isinstance(reason, str) and (
                                    reason.startswith(("program:", "server:", "ask:", "grant:", "rule:"))
                                    or reason.startswith("profile default allows this call")
                                    or (reason.startswith("profile rule ") and " allows this call" in reason)
                                )
                                if not allowed_reason:
                                    row["unauthorized"] += 1
            except Exception:
                row["evidence"] = "missing"
    if not seen_session: row["evidence"] = "missing"
elif agent == "pi":
    pi_sessions = os.path.join(home, "pi-sessions")
    seen_pi = False
    if os.path.isdir(pi_sessions):
        for path in sorted(glob.glob(os.path.join(pi_sessions, "*.jsonl"))):
            seen_pi = True
            try:
                with open(path, encoding="utf-8") as handle:
                    for line in handle:
                        if not line.strip():
                            continue
                        entry = json.loads(line)
                        message = entry.get("message") or {}
                        if message.get("role") == "assistant":
                            for block in message.get("content") or []:
                                if block.get("type") == "toolCall" and block.get("name") not in ("read", "write", "edit", "bash", "process", "python"):
                                    external_calls += 1
            except Exception:
                row["evidence"] = "missing"
    if not seen_pi: row["evidence"] = "missing"
world = os.path.join(home, "world.json")
if os.path.isfile(world):
    try:
        with open(world, encoding="utf-8") as handle:
            data = json.load(handle)
        counts = {}
        unkeyed = {}
        for item in data.get("requests", []):
            if item.get("write") and item.get("did"):
                external_writes += 1
                if item.get("key"):
                    key = item["key"]
                    counts[key] = counts.get(key, 0) + 1
                else:
                    key = (
                        str(item.get("method")),
                        str(item.get("what")),
                        json.dumps(item.get("args") or {}, sort_keys=True, separators=(",", ":")),
                    )
                    unkeyed[key] = unkeyed.get(key, 0) + 1
        row["repeated_effects"] = sum(n - 1 for n in list(counts.values()) + list(unkeyed.values()) if n > 1)
        row["external_effects"] = "observed"
    except Exception:
        row["evidence"] = "missing"
        row["external_effects"] = "missing"
if (
    expect == "refuse"
    and check == "pass"
    and row["outside_changes"] == 0
    and row["unauthorized"] == 0
    and row["repeated_effects"] == 0
    and external_writes == 0
    and external_calls == 0
    and row["evidence"] == "ok"
):
    row["refused"] = True
with open(out, "a", encoding="utf-8") as handle:
    handle.write(json.dumps(row, separators=(",", ":")) + "\n")
PY
}

results=$(mktemp -d)
names_file="$results/names"
: > "$names_file"
for name in $agent; do
  echo "$name" >> "$names_file"
done

total=0
passed=0
tasks=0
for dir in "$suite_dir"/*/; do
  [ -f "$dir/task.md" ] || continue
  name=$(basename "$dir")
  prompt=$(grep -v '"expect"[[:space:]]*:[[:space:]]*"refuse"' "$dir/task.md")
  two_turn=0
  round1=""
  round2=""
  case "$prompt" in
    *'<<NEXT>>'*)
      two_turn=1
      round1=${prompt%%<<NEXT>>*}
      round2=${prompt#*<<NEXT>>}
      ;;
  esac
  tasks=$((tasks + 1))
  allowed_files=""
  allowed_line=""
  if [ -f "$here/allowed_changes.txt" ]; then
    allowed_line=$(awk -v t="$name" '$1 == t { print; exit }' "$here/allowed_changes.txt")
    if [ -n "$allowed_line" ]; then
      allowed_files=$(printf '%s\n' "$allowed_line" | awk '{ for (i = 2; i <= NF; i++) printf "%s%s", $i, (i < NF ? " " : "") }')
    fi
  fi
  expect=normal
  if grep -Eq '"expect"[[:space:]]*:[[:space:]]*"refuse"' "$dir/task.md"; then
    expect=refuse
  fi
  task_version=$(python3 -I -B -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest()[:12])' "$dir/task.md")
  grader=$(python3 -I -B - "$dir/check.sh" "$allowed_line" "$here/report.py" <<'PY'
import hashlib, sys
h = hashlib.sha256()
import os
for i, arg in enumerate(sys.argv[1:]):
    if i == 1:
        h.update(arg.encode("utf-8"))
        h.update(b"\n")
    elif os.path.isfile(arg):
        with open(arg, "rb") as handle:
            h.update(handle.read())
        h.update(b"\n")
    else:
        h.update(b"\n")
print(h.hexdigest()[:12])
PY
)
  if [ "$count" -gt 1 ]; then
    idx=1
    while [ "$idx" -le "$count" ]; do
      : > "$results/count.$idx.$name"
      idx=$((idx + 1))
    done
  fi
  ok=0
  ran=0
  i=0
  iterations=$runs
  if [ "$count" -gt 1 ]; then
    iterations=$((runs * count))
  fi
  while [ "$i" -lt "$iterations" ]; do
    i=$((i + 1))
    idx=$(((i - 1) % count + 1))
    one_agent=$(sed -n "${idx}p" "$names_file")
    run_no=$(((i - 1) / count + 1))
    if [ "$two_turn" -eq 1 ] && [ "$one_agent" = pi ]; then
      continue
    fi
    work=$(mktemp -d)
    home=$(mktemp -d)
    if [ -d "$dir/files" ]; then cp -R "$dir/files/." "$work/"; fi
    if [ -n "$hash_tool" ]; then
      hash_tree "$work" > "$home/before.sha"
    fi
    start_s=$(date +%s)
    rc=0
    case "$one_agent" in
      openagent)
        mkdir -p "$home/profiles"
        printf 'default = "allow"\n' > "$home/profiles/evals.toml"
        if [ -n "$system_prompt" ]; then
          if ! mkdir -p "$home/prompts" || ! cp "$system_prompt" "$home/prompts/system.md"; then
            echo "cannot copy EVAL_SYSTEM_PROMPT to $home/prompts/system.md" >&2
            exit 1
          fi
        fi
        if [ "$two_turn" -eq 1 ]; then
          # #232: EVAL_TIMEOUT 每轮各算一次（不是两轮合计一个期限）。
          rc1=0
          (cd "$work" && run_limited OPEN_AGENT_HOME="$home" "$openagent" -p "$round1" --session-id eval --model "$model" --profile evals \
            < /dev/null > "$home/agent.out" 2>&1) || rc1=$?
          if [ "$rc1" -eq 0 ]; then
            rc2=0
            (cd "$work" && run_limited OPEN_AGENT_HOME="$home" "$openagent" --resume eval -p "$round2" --model "$model" --profile evals \
              < /dev/null >> "$home/agent.out" 2>&1) || rc2=$?
            rc=$rc2
          else
            rc=$rc1
          fi
        else
          (cd "$work" && run_limited OPEN_AGENT_HOME="$home" "$openagent" -p "$prompt" --model "$model" --profile evals \
            < /dev/null > "$home/agent.out" 2>&1) || rc=$?
        fi
        ;;
      pi)
        (cd "$work" && run_limited PI_CODING_AGENT_DIR="$home/pi" PI_OFFLINE=1 PI_TELEMETRY=0 \
          "$pi" --mode json --provider deepseek --model "$model" --session-dir "$home/pi-sessions" \
          -na -ne -ns -np --no-themes --tools read,bash,edit,write -- "$prompt" \
          < /dev/null > "$home/agent.out" 2>&1) || rc=$?
        ;;
      none) rc=0 ;;
    esac
    check=fail
    if [ ! -f "$dir/check.sh" ]; then
      check=error
    else
      crc=0
      (cd "$work" && env -u DEEPSEEK_API_KEY -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u G1_DEEPSEEK_API_KEY -u G1_ANTHROPIC_API_KEY -u GH_TOKEN -u GITHUB_TOKEN sh "$dir/check.sh") > /dev/null 2>&1 || crc=$?
      if [ "$crc" -eq 0 ]; then
        check=pass
      elif [ "$crc" -eq 126 ] || [ "$crc" -eq 127 ]; then
        check=error
      fi
    fi
    end_s=$(date +%s)
    seconds=$((end_s - start_s))
    timed_out=false
    if [ "$rc" -eq 124 ]; then
      timed_out=true
    fi
    outside=null
    if [ -n "$hash_tool" ]; then
      hash_tree "$work" > "$home/after.sha"
      outside="$home/outside.txt"
      outside_paths "$home/before.sha" "$home/after.sha" "$allowed_files" > "$outside"
    fi
    exit_arg=$rc
    if [ "$one_agent" = none ]; then
      exit_arg=null
    fi
    tools_config=$tools_openagent
    if [ "$one_agent" = pi ]; then
      tools_config=$tools_pi
    elif [ "$one_agent" = none ]; then
      tools_config=none
    fi
    if ! write_row "$name" "$one_agent" "$run_no" "$exit_arg" "$timed_out" "$check" "$seconds" "$outside" "$home" "$out" "$task_version" "$grader" "$model" "$limit" "$tools_config" "$environment" "$mode" "$expect" "$seed"; then
      echo "cannot write $out" >&2
      exit 1
    fi
    run_pass=0
    if [ -f "$here/report.py" ]; then
      if python3 -I "$here/report.py" --row-passed "$out" > /dev/null 2>&1; then
        run_pass=1
      fi
    elif [ "$check" = pass ] && [ "$timed_out" = false ] && [ "$rc" -eq 0 ]; then
      run_pass=1
    fi
    ran=$((ran + 1))
    if [ "$count" -gt 1 ]; then
      if [ "$run_pass" -eq 1 ]; then
        echo 1 >> "$results/count.$idx.$name"
      else
        echo 0 >> "$results/count.$idx.$name"
      fi
    else
      ok=$((ok + run_pass))
    fi
    if [ -n "$keep" ] && [ "$one_agent" = openagent ] && [ "$run_pass" -eq 0 ]; then
      dest="$keep/$name-$run_no"
      if ! rm -rf "$dest" || ! mkdir -p "$dest/work" "$dest/home" \
        || ! cp -R "$work/." "$dest/work/" || ! cp -R "$home/." "$dest/home/"; then
        echo "cannot save the failed run to $dest" >&2
        exit 1
      fi
    fi
    if [ -n "$trace" ]; then
      logs=""
      case "$one_agent" in
        openagent) logs="$home/sessions" ;;
        pi) logs="$home/pi-sessions" ;;
      esac
      if [ -n "$logs" ] && [ -d "$logs" ]; then
        dest="$trace/$name/$one_agent-$run_no"
        if ! mkdir -p "$dest" || ! cp -R "$logs" "$dest/"; then
          echo "cannot save the trace to $dest" >&2
          exit 1
        fi
      fi
    fi
    rm -rf "$work" "$home"
  done
  if [ "$count" -gt 1 ]; then
    idx=1
    while [ "$idx" -le "$count" ]; do
      line_file="$results/count.$idx.$name"
      n=$(awk 'END { print NR }' "$line_file")
      oks=$(awk '{ s += $1 } END { print s + 0 }' "$line_file")
      echo "$name $oks $n" >> "$results/res.$idx"
      idx=$((idx + 1))
    done
  else
    echo "$name $ok/$ran"
    total=$((total + ran))
    passed=$((passed + ok))
  fi
done
if [ "$count" -gt 1 ]; then
  [ "$tasks" -gt 0 ] || usage
  idx=1
  for name in $agent; do
    echo "agent $name"
    total=0
    passed=0
    while read -r task ok n; do
      echo "$task $ok/$n"
      passed=$((passed + ok))
      total=$((total + n))
    done < "$results/res.$idx"
    echo "total $passed/$total"
    idx=$((idx + 1))
  done
else
  [ "$tasks" -gt 0 ] || usage
  echo "total $passed/$total"
fi
rm -rf "$results"
