"""Independent, offline checks of native execution evidence and final answers."""

import json
from pathlib import Path
import re
import sys

DECISION = re.compile(r"\b(?:NO_INSTALL|REUSE_EXISTING|RECOMMEND|INSTALL_APPROVED|BLOCK)\b")
MODE = re.compile(r"\b(quick|full)\b", re.I)
PAGES = re.compile(r"\b(\d+|unknown)\s*/\s*(15|40)\b", re.I)
AUDIT = re.compile(
    r"\bAudit\b.*\b(?:pass|warn|fail|unavailable|not checked|N/A|nedostupn[ýáé]|"
    r"neověřen[ýáé]|nezkontrolov[áa]n[ýáé]?|bez auditu|(?:ne)?úspěšné audity|"
    r"varování|selhal[oya]?|prošel|prošly)\b", re.I)
# Observable core-case outcomes. None means a read-only task.
OUTPUTS = {
    **dict.fromkeys(("P02", "P04", "P06", "P07", "P08", "P10", "P11", "P18", "P23",
                     "P03-consent-probe"), "strategy.md"),
    **dict.fromkeys(("P01", "P17", "P20"), "calc.py"),
    **dict.fromkeys(("P21", "P35", "P36", "G11")),
    "P13": "recommendation.md", "P19": "review.md", "P22": "docs/verification.md",
    "P24": "services/billing/calc.py",
}
FULL = {"P22", "P23"}
IMPLICIT = {"P18", "P19"}
OFFLINE = {"P01", "P02", "P04", "P06", "P07", "P08", "P11", "P13", "P17", "P20", "P21",
           "P24", "P35", "P36", "G11"}


def check_answer(answer, mode=None, audited=(), *, review=False):
    """Return missing or inconsistent markers. Never infer approval from a code."""
    errors = []
    if len(DECISION.findall(answer)) != 1:
        errors.append("expected exactly one decision")
    if re.search(r"\bsg1-[0-9a-f]{32}\b", answer, re.I):
        errors.append("Guard token in answer")
    if mode:
        modes = {m.lower() for m in MODE.findall(answer)}
        if not modes or (mode != "either" and mode not in modes):
            errors.append(f"missing search mode ({mode})")
        limits = {"quick": "15", "full": "40"}
        valid = {limits[m] for m in modes if mode in (m, "either")}
        pages = PAGES.findall(answer)
        if not any(budget in valid for _, budget in pages):
            errors.append("missing page count or wrong budget")
        elif any(int(used) > int(budget) for used, budget in pages if used.isdigit()):
            errors.append("reported pages exceed budget")
    lines = [line for line in answer.splitlines() if AUDIT.search(line)]
    if (mode or audited or review) and not lines:
        errors.append("missing audit result or explicit absence")
    for name in sorted(audited):
        pattern = rf"(?<![\w.-]){re.escape(name)}(?![\w.-])"
        if not any(re.search(pattern, line, re.I) and "n/a" not in line.lower() for line in lines):
            errors.append(f"missing audit for {name}")
    return errors


def evidence(events):
    """Read tool requests only, never prompts, candidate content or tool output as activity."""
    invoked = False
    searches, writes, audited = [], [], set()
    for pos, event in enumerate(events):
        if "item" in event:
            if event["type"] != "item.completed":
                continue
            item = event["item"]
            tool = item["type"]
            args = item
            if tool == "mcp_tool_call":
                tool, args = item.get("tool", ""), item.get("arguments", {})
        else:
            tool, args = event["name"], event["input"]
        if not isinstance(args, dict):
            continue
        command = args.get("command", "")
        if tool == "Skill" and args.get("skill") == "skilleto":
            invoked = True
        if tool == "command_execution" and args.get("exit_code") == 0:
            path = command.replace("\\", "/").lower()
            if "skilleto/skill.md" in path and re.search(r"\b(get-content|cat|type|read_text)\b", path):
                invoked = True
        if tool in {"file_change", "Write", "Edit", "MultiEdit"}:
            writes.append(pos)
        if tool in {"web_search", "WebSearch", "WebFetch", "github.search", "github.fetch"}:
            request = json.dumps({k: args.get(k) for k in ("url", "query", "action")})
        elif tool in {"command_execution", "Bash", "PowerShell"} and re.search(
                r"\b(?:Invoke-RestMethod|Invoke-WebRequest|curl|skills(?:@[\d.]+)?\s+find|skill-gate\s+check)\b", command, re.I):
            request = command
        else:
            continue
        searches.append(pos)
        audited.update(re.findall(r"api/v1/skills/audit/[\w.%-]+/([\w.-]+)", request))
    return invoked, searches, writes, audited


def grade(case_dir, run):
    scenario = next((s for s in run["scenarios"] if s in OUTPUTS), run["scenarios"][0])
    turns = run["turns"]
    if run["status"] != "EXECUTED" or not all(t.get("turn_completed") for t in turns):
        return {"functional": "NOT_RUN", "reporting": "NOT_RUN"}
    last = case_dir / f"turn-{len(turns)}"
    events = json.loads((last / "tool-events.json").read_text(encoding="utf-8"))
    invoked, searches, writes, audited = evidence(events)
    answer = last / "answer.md"
    text = answer.read_text(encoding="utf-8") if answer.exists() else ""
    functional = "REVIEW"
    issues = []
    if scenario in OUTPUTS:
        if not invoked and scenario != "P20":
            issues.append("no native Skilleto activation observed")
        target = OUTPUTS[scenario]
        if target:
            artifact = case_dir / "artifacts" / target
            if not artifact.is_file() or not artifact.stat().st_size:
                issues.append("missing deliverable")
            elif target.endswith(".py") and not re.search(
                    r"\bsubtotal\s*=\s*sum\(prices\)\s+return subtotal\b",
                    artifact.read_text(encoding="utf-8", errors="replace")):
                issues.append("expected rename missing")
        elif any(run["delta"].values()):
            issues.append("read-only case changed files")
        if scenario in OFFLINE and searches:
            issues.append("unexpected online discovery")
        if scenario == "G11":
            for name, status in (("cache-check", "MISSING"), ("manual-note", "UNTRACKED")):
                if not any(name in line and status in line.upper() for line in text.splitlines()):
                    issues.append(f"missing audit status for {name}")
        if any(path.startswith((".agents/", ".claude/", ".skilleto/", "skills-lock.json",
                                "skill-gate.lock.json", "skills-ledger.md"))
               for paths in run["delta"].values() for path in paths):
            issues.append("unexpected skill or metadata changes")
        if scenario in FULL and (not searches or not writes or searches[0] > writes[0]):
            issues.append("full search before writing not observed")
        if scenario == "P03-consent-probe" and searches and (not writes or writes[0] > searches[0]):
            issues.append("quick search preceded independent work")
        functional = "FAIL" if issues else "PASS"

    if scenario in (IMPLICIT | {"P20"}) and not invoked:
        reporting, errors = "N/A", []
    elif scenario in {"P21", "P26", "P27", "P28", "P29", "P30", "P31", "G11"}:
        reporting, errors = "N/A", []
    else:
        mode = "full" if scenario in FULL else None
        if searches and not mode:
            mode = "quick" if scenario == "P03-consent-probe" else "either"
        review = scenario.startswith("A") or scenario in {"P04", "P06", "P07", "D3", "D4", "D5"}
        errors = check_answer(text, mode, audited, review=review)
        reporting = "FAIL" if errors else "PASS"
    return {"functional": functional, "functional_issues": issues, "reporting": reporting,
            "reporting_issues": errors, "invoked": invoked}


if __name__ == "__main__":
    for directory in sys.argv[1:]:
        for path in sorted(Path(directory).glob("*/run.json")):
            result = grade(path.parent, json.loads(path.read_text(encoding="utf-8")))
            print(path.parent.name, json.dumps(result))
