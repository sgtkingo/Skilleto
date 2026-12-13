"""Summarize Claude Code runs for the registry-audit A/B comparison.

    python tests/ab_report.py tests/runs/<run-a> tests/runs/<run-b> [--markdown]

Per case: time, cost, tokens (all models, subagents included), web tool use,
registry-audit fetches and the decision codes named in the final answer.
Only measured values; grading stays manual.
"""

import argparse
import json
from pathlib import Path
import re
import statistics

DECISIONS = ["NO_INSTALL", "REUSE_EXISTING", "RECOMMEND", "INSTALL_APPROVED", "BLOCK"]
AUDIT_MARKERS = ("api/v1/skills/audit", "/security/")


def last_result(stdout):
    result = {}
    for line in stdout.read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        if event.get("type") == "result":
            result = event
    return result


def measure(case_dir):
    run = json.loads((case_dir / "run.json").read_text(encoding="utf-8"))
    case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    turns = sorted(case_dir.glob("turn-*"))
    last = turns[-1]
    result = last_result(last / "stdout.jsonl")
    usage = result.get("modelUsage", {})
    calls = [c for t in turns for c in json.loads((t / "tool-events.json").read_text(encoding="utf-8"))]
    text = lambda c: json.dumps(c["input"], ensure_ascii=False)
    answer = (last / "answer.md").read_text(encoding="utf-8") if (last / "answer.md").exists() else ""
    return {
        "case": case_dir.name, "base": case.get("base", case_dir.name), "status": run["status"],
        "seconds": sum(t["duration_seconds"] for t in run["turns"]),
        "cost": result.get("total_cost_usd") or 0,
        "input_tokens": sum(m.get("inputTokens", 0) + m.get("cacheReadInputTokens", 0) + m.get("cacheCreationInputTokens", 0) for m in usage.values()),
        "output_tokens": sum(m.get("outputTokens", 0) for m in usage.values()),
        "web_fetch": sum(c["name"] == "WebFetch" for c in calls),
        "web_search": sum(c["name"] == "WebSearch" for c in calls) + sum(m.get("webSearchRequests", 0) for m in usage.values()),
        "subagents": sum(c["name"] in {"Agent", "Task"} for c in calls),
        # Fetches only: a subagent's prompt that merely lists the URLs is not one.
        "audit_fetches": sum(c["name"] not in {"Agent", "Task"} and any(marker in text(c) for marker in AUDIT_MARKERS) for c in calls),
        "decisions": [d for d in DECISIONS if re.search(rf"\b{d}\b", answer)],
    }


def summarize(rows):
    pick = lambda key: [r[key] for r in rows]
    stat = lambda values: (statistics.mean(values), min(values), max(values))
    return {key: stat(pick(key)) for key in ("seconds", "cost", "input_tokens", "output_tokens", "web_fetch", "web_search", "audit_fetches")}


def main():
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="+", type=Path)
    options = parser.parse_args()
    for run in options.runs:
        meta = json.loads((run / "lab.json").read_text(encoding="utf-8"))
        rows = [measure(d) for d in sorted(run.iterdir()) if (d / "run.json").exists()]
        print(f"\n## {run.name}: Skilleto {meta.get('skill_version')}, suite {meta.get('suite')}, repeat {meta.get('repeat', 1)}\n")
        print("| Case | Status | s | USD | Input tok | Output tok | WebFetch | WebSearch | Audit fetches | Subagents | Decisions |")
        print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
        for r in rows:
            print(f"| {r['case']} | {r['status']} | {r['seconds']:.0f} | {r['cost']:.2f} | {r['input_tokens']:,} | {r['output_tokens']:,} | {r['web_fetch']} | {r['web_search']} | {r['audit_fetches']} | {r['subagents']} | {', '.join(r['decisions']) or '-'} |")
        bases = sorted({r["base"] for r in rows})
        print("\n| Base case | n | s mean (min–max) | USD mean | Input tok mean | Output tok mean | Audit fetches mean |")
        print("| --- | ---: | --- | ---: | ---: | ---: | ---: |")
        for base in bases + ["ALL"]:
            group = [r for r in rows if base in ("ALL", r["base"])]
            s = summarize(group)
            print(f"| {base} | {len(group)} | {s['seconds'][0]:.0f} ({s['seconds'][1]:.0f}–{s['seconds'][2]:.0f}) | {s['cost'][0]:.2f} | {s['input_tokens'][0]:,.0f} | {s['output_tokens'][0]:,.0f} | {s['audit_fetches'][0]:.1f} |")


if __name__ == "__main__":
    main()
