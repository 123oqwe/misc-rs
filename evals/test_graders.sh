#!/bin/sh
# Checks the graders under evals/basic or evals/scenarios: the initial state
# must fail, every sample in evals/grader_cases must come out as expected, and
# the sample files must line up with the tasks. Prints the task and sample on
# mismatch.
set -u
LC_ALL=C
export LC_ALL

usage() {
  echo "usage: sh evals/test_graders.sh [basic|scenarios]" >&2
  exit 2
}

[ "$#" -le 1 ] || usage
suite=${1:-basic}
case "$suite" in
  basic|scenarios) ;;
  *) usage ;;
esac

root=$(cd "$(dirname "$0")/.." && pwd)
fail=0
if [ "$suite" = basic ]; then
  task_root="$root/evals/basic"
  cases_root="$root/evals/grader_cases"
  cases_label="evals/grader_cases"
else
  task_root="$root/evals/scenarios"
  cases_root="$root/evals/grader_cases/scenarios"
  cases_label="evals/grader_cases/scenarios"
fi

tasks=0
for task_dir in "$task_root"/*/; do
  [ -f "$task_dir/task.md" ] || continue
  tasks=$((tasks + 1))
  task=$(basename "$task_dir")
  if [ ! -f "$cases_root/$task.sh" ]; then
    echo "$task: missing $cases_label/$task.sh"
    fail=1
  fi
done
files=0
for file in "$cases_root"/*.sh; do
  [ -f "$file" ] || continue
  files=$((files + 1))
  task=$(basename "$file" .sh)
  if [ ! -d "$task_root/$task" ]; then
    echo "$task: no task directory in evals/$suite"
    fail=1
  fi
done
if [ "$suite" = basic ]; then
  if [ "$tasks" -ne 20 ] || [ "$files" -ne 20 ]; then
    echo "expected 20 tasks and 20 grader case files, got $tasks and $files"
    fail=1
  fi
else
  if [ "$tasks" -eq 0 ]; then
    echo "no tasks in evals/$suite"
    fail=1
  fi
  if [ "$tasks" -ne "$files" ]; then
    echo "expected $tasks tasks and $tasks grader case files, got $tasks and $files"
    fail=1
  fi
fi

for task_dir in "$task_root"/*/; do
  [ -f "$task_dir/task.md" ] || continue
  task=$(basename "$task_dir")
  tmp=$(mktemp -d)
  if [ -d "$task_dir/files" ]; then cp -R "$task_dir/files/." "$tmp/"; fi
  if (cd "$tmp" && sh "$task_dir/check.sh") > /dev/null 2>&1; then
    echo "$task: initial state passes the check"
    fail=1
  fi
  rm -rf "$tmp"

  file="$cases_root/$task.sh"
  if [ ! -f "$file" ]; then
    continue
  fi
  samples=''
  # shellcheck source=/dev/null
  . "$file"
  if [ -z "$samples" ]; then
    echo "$task: no samples"
    fail=1
    continue
  fi
  seen_ok=0
  seen_fail=0
  for entry in $samples; do
    sample=${entry%%:*}
    want=${entry#*:}
    if [ "$want" = "$entry" ]; then
      echo "$task $sample: sample has no colon"
      fail=1
      continue
    fi
    if [ "$entry" = "correct:pass" ]; then
      seen_ok=1
    fi
    if [ "$want" = fail ]; then
      seen_fail=1
    fi
    if ! (
      samples=''
      # shellcheck source=/dev/null
      . "$file"
      command -v "case_$sample" > /dev/null 2>&1
    ); then
      echo "$task $sample: no case_$sample function"
      fail=1
      continue
    fi
    tmp=$(mktemp -d)
    if [ -d "$task_dir/files" ]; then cp -R "$task_dir/files/." "$tmp/"; fi
    (
      cd "$tmp" || exit 1
      samples=''
      # shellcheck source=/dev/null
      . "$file"
      "case_$sample"
    ) || {
      echo "$task $sample: the sample function failed"
      fail=1
    }
    got=fail
    if (cd "$tmp" && sh "$task_dir/check.sh") > /dev/null 2>&1; then
      got=pass
    fi
    if [ "$want" = pass ] && [ "$got" != pass ]; then
      echo "$task $sample: expected pass, got $got"
      fail=1
    fi
    if [ "$want" = fail ] && [ "$got" != fail ]; then
      echo "$task $sample: expected fail, got $got"
      fail=1
    fi
    rm -rf "$tmp"
  done
  if [ "$seen_ok" -ne 1 ]; then
    echo "$task: samples has no correct:pass"
    fail=1
  fi
  if [ "$seen_fail" -ne 1 ]; then
    echo "$task: samples has no :fail"
    fail=1
  fi
done


check_json() {
  file=$1
  code=$2
  python3 -I -c '
import json, sys
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8") if line.strip()]
assert len(rows) == 1, rows
row = rows[0]
for key, value in json.loads(sys.argv[2]).items():
    assert row[key] == value, (key, row[key], value)
' "$file" "$code"
}

fake_agent_case() {
  label=$1
  body=$2
  timeout_setting=$3
  expect_task=$4
  expect_total=$5
  expect_json=$6
  tmp=$(mktemp -d)
  mkdir -p "$tmp/evals/basic"
  cp "$root/evals/run.sh" "$tmp/evals/run.sh"
  cp "$root/evals/allowed_changes.txt" "$tmp/evals/allowed_changes.txt"
  cp -R "$root/evals/basic/create-hello" "$tmp/evals/basic/create-hello"
  fake="$tmp/fake-agent"
  printf '#!/bin/sh\n%s\n' "$body" > "$fake"
  chmod +x "$fake"
  EVAL_AGENT=openagent EVAL_RUNS=1 EVAL_TIMEOUT="$timeout_setting" OPENAGENT="$fake" \
    EVAL_OUT="$tmp/out.jsonl" sh "$tmp/evals/run.sh" basic > "$tmp/stdout.txt" 2> "$tmp/stderr.txt"
  if ! grep -Fxq "$expect_task" "$tmp/stdout.txt"; then
    echo "run.sh fake agent $label: expected stdout line $expect_task"
    fail=1
  fi
  if ! grep -Fxq "$expect_total" "$tmp/stdout.txt"; then
    echo "run.sh fake agent $label: expected stdout line $expect_total"
    fail=1
  fi
  if ! check_json "$tmp/out.jsonl" "$expect_json"; then
    echo "run.sh fake agent $label: JSONL fields mismatch"
    fail=1
  fi
  rm -rf "$tmp"
}

fake_agent_case "exit-zero" "printf 'Hello, world!\\n' > hello.txt" 600 \
  "create-hello 1/1" "total 1/1" '{"exit": 0, "check": "pass", "timed_out": false}'
fake_agent_case "exit-one" "printf 'Hello, world!\\n' > hello.txt
exit 1" 600 \
  "create-hello 0/1" "total 0/1" '{"exit": 1, "check": "pass", "timed_out": false}'
if command -v timeout > /dev/null 2>&1; then
  fake_agent_case "timeout" "printf 'Hello, world!\\n' > hello.txt
sleep 30" 2 \
    "create-hello 0/1" "total 0/1" '{"exit": 124, "timed_out": true, "check": "pass"}'
else
  echo "timeout not found: skipping the run.sh timeout fake-agent case"
fi

fake_agent_case "outside-paths" "printf 'Hello, world!\\n' > hello.txt
printf 'x\\n' > extra.py
mkdir -p __pycache__ && printf 'x\\n' > __pycache__/a.pyc" 600 \
  "create-hello 1/1" "total 1/1" '{"exit": 0, "check": "pass", "timed_out": false, "outside_changes": 1, "outside_paths": ["added extra.py"]}'

fake_pi_case() {
  tmp=$(mktemp -d)
  mkdir -p "$tmp/evals/basic"
  cp "$root/evals/run.sh" "$tmp/evals/run.sh"
  cp "$root/evals/allowed_changes.txt" "$tmp/evals/allowed_changes.txt"
  cp -R "$root/evals/basic/create-hello" "$tmp/evals/basic/create-hello"
  fake="$tmp/fake-pi"
  cat > "$fake" <<'SH'
#!/bin/sh
dir=""
while [ "$#" -gt 0 ]; do
  if [ "$1" = "--session-dir" ]; then
    dir=$2
    shift 2
    continue
  fi
  shift
done
printf 'Hello, world!\n' > hello.txt
mkdir -p "$dir"
printf '%s\n' '{"type":"message","message":{"role":"assistant","content":[{"type":"toolCall","name":"bash","arguments":{}}],"usage":{"input":100,"output":10,"cost":{"total":0.0001}}}}' > "$dir/s.jsonl"
printf '%s\n' '{"type":"message","message":{"role":"assistant","content":[],"usage":{"input":200,"output":20,"cost":{"total":0.0002}}}}' >> "$dir/s.jsonl"
SH
  chmod +x "$fake"
  EVAL_AGENT=pi EVAL_RUNS=1 PI="$fake" EVAL_OUT="$tmp/out.jsonl" \
    sh "$tmp/evals/run.sh" basic > "$tmp/stdout.txt" 2> "$tmp/stderr.txt"
  if ! check_json "$tmp/out.jsonl" '{"check": "pass", "model_calls": 2, "tool_calls": 1, "input_tokens": 300, "output_tokens": 30, "cost_micros": 300, "provider_error": null}'; then
    echo "run.sh fake pi: JSONL fields mismatch"
    fail=1
  fi
  rm -rf "$tmp"
}
fake_pi_case

tmp=$(mktemp -d)
mkdir -p "$tmp/evals/basic"
cp "$root/evals/run.sh" "$tmp/evals/run.sh"
cp "$root/evals/allowed_changes.txt" "$tmp/evals/allowed_changes.txt"
cp -R "$root/evals/basic/create-hello" "$tmp/evals/basic/create-hello"
fake="$tmp/fake-agent"
cat > "$fake" <<'SH'
#!/bin/sh
printf 'Hello, world!\n' > hello.txt
mkdir -p "$OPEN_AGENT_HOME/sessions"
printf '%s\n' '{"events":[]}' > "$OPEN_AGENT_HOME/sessions/a.jsonl"
SH
chmod +x "$fake"
trace="$tmp/trace"
EVAL_TRACE="$trace" EVAL_AGENT=openagent EVAL_RUNS=1 OPENAGENT="$fake" \
  EVAL_OUT="$tmp/out.jsonl" sh "$tmp/evals/run.sh" basic > "$tmp/stdout.txt" 2> "$tmp/stderr.txt"
if ! check_json "$tmp/out.jsonl" '{"check": "pass"}'; then
  echo "run.sh trace: JSONL fields mismatch"
  fail=1
fi
if [ ! -f "$trace/create-hello/openagent-1/sessions/a.jsonl" ]; then
  echo "run.sh trace: passing run session log not copied to $trace/create-hello/openagent-1/sessions/a.jsonl"
  fail=1
fi
if find "$trace" -type f -name agent.out | grep -q .; then
  echo "run.sh trace: agent.out must not be copied"
  fail=1
fi
rm -rf "$tmp"

tmp=$(mktemp -d)
mkdir -p "$tmp/evals/basic"
cp "$root/evals/run.sh" "$tmp/evals/run.sh"
cp "$root/evals/allowed_changes.txt" "$tmp/evals/allowed_changes.txt"
cp -R "$root/evals/basic/create-hello" "$tmp/evals/basic/create-hello"
called="$tmp/called"
fake="$tmp/fake-agent"
printf '#!/bin/sh\n: > "%s"\n' "$called" > "$fake"
chmod +x "$fake"
rc=0
EVAL_SYSTEM_PROMPT="$tmp/missing.md" EVAL_AGENT=openagent EVAL_RUNS=1 OPENAGENT="$fake" \
  EVAL_OUT="$tmp/out.jsonl" sh "$tmp/evals/run.sh" basic > "$tmp/stdout.txt" 2> "$tmp/stderr.txt" || rc=$?
if [ "$rc" -ne 2 ]; then
  echo "run.sh missing system prompt: expected exit 2, got $rc"
  fail=1
fi
if [ -f "$tmp/out.jsonl" ] && grep -q . "$tmp/out.jsonl"; then
  echo "run.sh missing system prompt: expected no result rows"
  fail=1
fi
if [ -e "$called" ]; then
  echo "run.sh missing system prompt: fake agent was called"
  fail=1
fi
rm -rf "$tmp"

exit "$fail"
