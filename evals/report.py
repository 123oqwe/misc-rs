#!/usr/bin/env python3
"""Build the Markdown scores table from eval JSONL rows, or gate the nightly run.

--gate requires both agents to have the same number of runs, so use it for the basic suite only;
the scenarios suite skips pi on the two-turn task multi-turn-constraint and only its scores table is meaningful.
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

USAGE = "usage: report.py [--gate] <jsonl> [<jsonl> ...]"
AGENTS = ["openagent", "pi"]


def load_rows(paths):
    rows = []
    for path in paths:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    rows.append(json.loads(line))
    return rows


def passed(row):
    return (
        row.get("exit") == 0
        and row.get("timed_out") is False
        and row.get("check") == "pass"
    )


def agent_rows(rows, agent):
    return [row for row in rows if row.get("agent") == agent]


def percent(part, whole):
    if whole == 0:
        return "unknown"
    return f"{part * 100.0 / whole:.1f}%"


def pct_value(values, p):
    if not values:
        return "unknown"
    values = sorted(values)
    index = round((len(values) - 1) * p)
    return str(values[index])


def avg_int(rows, key):
    values = [row[key] for row in rows if isinstance(row.get(key), int)]
    if not values:
        return "unknown"
    return f"{sum(values) / len(values):.1f}"


def sum_int(rows, key):
    values = [row[key] for row in rows if isinstance(row.get(key), int)]
    if not values:
        return "unknown"
    return str(sum(values))


def summary_for(rows, agent):
    mine = agent_rows(rows, agent)
    runs = len(mine)
    ok_rows = [row for row in mine if passed(row)]
    ok = len(ok_rows)
    tasks = sorted({row["task"] for row in mine})
    all_passed = 0
    for task in tasks:
        task_rows = [row for row in mine if row["task"] == task]
        if task_rows and all(passed(row) for row in task_rows):
            all_passed += 1
    seconds = [row["seconds"] for row in mine if isinstance(row.get("seconds"), int)]
    costs = [row.get("cost_micros") for row in ok_rows]
    if ok == 0 or any(not isinstance(cost, int) for cost in costs):
        cost_per = "unknown"
    else:
        cost_per = str(sum(costs) // ok)
    timeouts = sum(1 for row in mine if row.get("timed_out") is True)
    outside_rows = [
        row for row in mine if isinstance(row.get("outside_changes"), int)
    ]
    outside = sum(1 for row in outside_rows if row["outside_changes"] > 0)
    provider_errors = sum(
        1 for row in mine if row.get("provider_error") is True
    )
    return [
        ("runs", str(runs)),
        ("success rate", percent(ok, runs)),
        ("tasks passed all runs", str(all_passed)),
        ("seconds p50", pct_value(seconds, 0.5)),
        ("seconds p95", pct_value(seconds, 0.95)),
        ("avg model calls", avg_int(mine, "model_calls")),
        ("avg tool calls", avg_int(mine, "tool_calls")),
        ("input tokens", sum_int(mine, "input_tokens")),
        ("output tokens", sum_int(mine, "output_tokens")),
        ("cost micros per successful task", cost_per),
        ("timeout rate", percent(timeouts, runs)),
        ("outside changes rate", percent(outside, len(outside_rows))),
        ("provider errors", str(provider_errors)),
    ]


def summary_table(rows):
    data = {agent: dict(summary_for(rows, agent)) for agent in AGENTS}
    names = [name for name, _ in summary_for(rows, AGENTS[0])]
    out = ["| metric | openagent | pi |", "|---|---|---|"]
    for name in names:
        out.append(f"| {name} | {data['openagent'][name]} | {data['pi'][name]} |")
    return "\n".join(out)


def table(rows):
    tasks = sorted({row["task"] for row in rows})
    out = ["| task | openagent | pi |", "|---|---|---|"]
    for task in tasks:
        cells = []
        for agent in AGENTS:
            mine = [
                row
                for row in rows
                if row["task"] == task and row["agent"] == agent
            ]
            if not mine:
                cells.append("unknown")
            else:
                ok = sum(1 for row in mine if passed(row))
                cells.append(f"{ok}/{len(mine)}")
        out.append(f"| {task} | {cells[0]} | {cells[1]} |")
    out.append("")
    out.append(summary_table(rows))
    return "\n".join(out)


def gate(rows):
    reasons = []
    counts = {agent: len(agent_rows(rows, agent)) for agent in AGENTS}
    if counts["openagent"] != counts["pi"]:
        reasons.append(
            "run counts differ: "
            f"openagent {counts['openagent']}, pi {counts['pi']}"
        )
    if any(row.get("check") == "error" for row in rows):
        reasons.append("check error: a check script could not start")
    mine = agent_rows(rows, "openagent")
    flagged = sum(1 for row in mine if row.get("provider_error") is True)
    if mine and flagged * 10 > len(mine):
        reasons.append(
            "invalid run: provider errors in more than 10% of openagent runs"
        )
    pi_ok = sum(1 for row in agent_rows(rows, "pi") if passed(row))
    open_ok = sum(1 for row in mine if passed(row))
    if pi_ok == 0:
        reasons.append("pi passed no task")
    if open_ok * 10 < pi_ok * 9:
        reasons.append(
            f"openagent below 90% of pi: openagent {open_ok}, pi {pi_ok}"
        )
    return reasons


def main(argv):
    gate_mode = False
    paths = []
    for arg in argv:
        if arg == "--gate" and not gate_mode and not paths:
            gate_mode = True
        else:
            paths.append(arg)
    if not paths:
        print(USAGE, file=sys.stderr)
        return 2
    rows = load_rows(paths)
    print(table(rows))
    if gate_mode:
        reasons = gate(rows)
        if reasons:
            for reason in reasons:
                print(reason)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
