#!/bin/sh
# Runs every task of one suite under evals/ and prints how many runs passed.
# Usage: evals/run.sh <suite>    (for example: evals/run.sh basic)
# EVAL_AGENT: openagent (default), pi, or none (run only the checks, to see that they fail first).
# EVAL_MODEL (default deepseek-flash), EVAL_RUNS (default 3), EVAL_TIMEOUT in seconds (default 600),
# OPENAGENT (default openagent), PI (default pi). The model key comes from DEEPSEEK_API_KEY.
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
case "$agent" in
  openagent|pi|none) ;;
  *) echo "unknown EVAL_AGENT: $agent (use openagent, pi or none)" >&2; exit 2 ;;
esac

total=0
passed=0
for dir in "$suite_dir"/*/; do
  [ -f "$dir/task.md" ] || continue
  name=$(basename "$dir")
  prompt=$(cat "$dir/task.md")
  ok=0
  i=0
  while [ "$i" -lt "$runs" ]; do
    i=$((i + 1))
    work=$(mktemp -d)
    home=$(mktemp -d)
    if [ -d "$dir/files" ]; then cp -R "$dir/files/." "$work/"; fi
    case "$agent" in
      openagent)
        mkdir -p "$home/profiles"
        printf 'default = "allow"\n' > "$home/profiles/evals.toml"
        (cd "$work" && OPEN_AGENT_HOME="$home" timeout "$limit" "$openagent" -p "$prompt" --model "$model" --profile evals \
          < /dev/null > "$home/agent.out" 2>&1) || true
        ;;
      pi)
        (cd "$work" && env -u GH_TOKEN -u GITHUB_TOKEN PI_CODING_AGENT_DIR="$home/pi" PI_OFFLINE=1 PI_TELEMETRY=0 \
          timeout "$limit" "$pi" --mode json --provider deepseek --model "$model" --session-dir "$home/pi-sessions" \
          -na -ne -ns -np --no-themes --tools read,bash,edit,write -- "$prompt" \
          < /dev/null > "$home/agent.out" 2>&1) || true
        ;;
      none) ;;
    esac
    if (cd "$work" && sh "$dir/check.sh") > /dev/null 2>&1; then ok=$((ok + 1)); fi
    rm -rf "$work" "$home"
  done
  echo "$name $ok/$runs"
  total=$((total + runs))
  passed=$((passed + ok))
done
[ "$total" -gt 0 ] || usage
echo "total $passed/$total"
