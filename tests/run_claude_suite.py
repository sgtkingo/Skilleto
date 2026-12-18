"""Test-only native Claude Code harness; counterpart of run_codex_suite.py.

Scenarios, snapshots and the evidence layout are shared with the Codex runner.
Every case is a real `claude -p` session and consumes the user's plan or API
budget. Execution status is recorded separately from human-judged test status.

    python tests/run_claude_suite.py prepare
    python tests/run_claude_suite.py run --output <output_dir> --workers 3

Sessions inherit the user's settings, model and personal skills. They run in
`acceptEdits` mode: file edits inside the test project are accepted, any other
action that needs approval is denied and recorded. Package runners and
installers are denied explicitly, even if the user's settings allow them.
"""

import argparse
import concurrent.futures
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

from run_codex_suite import REPO, SKILL, dump, snapshot, specs, write
from report_checks import grade
from history_cases import history_specs
from audit_cases import audit_specs
from delegation_cases import delegation_specs


# Live read-only web access is granted only where the scenario calls for it.
WEB_CASES = {"cli-consent-gate", "p22-full-established", "p23-full-command"}
PACKAGE_COMMANDS = ["npx", "npx.cmd", "npm", "npm.cmd", "pnpm", "yarn", "bunx", "pip", "uvx"]
DENIED = [f"{shell}({command}:*)" for shell in ("Bash", "PowerShell") for command in PACKAGE_COMMANDS]
# The init event also lists local sockets and memory paths; keep those out of evidence.
# History cases need a shell to hash, copy and remove files. Package runners
# stay denied, except npx where a case carries the user's install consent.
SHELLS = ["Bash", "PowerShell"]
INIT_FIELDS = ["type", "subtype", "cwd", "session_id", "tools", "mcp_servers", "model", "permissionMode", "claude_code_version", "agents", "skills", "plugins"]


def find_cli(explicit=None):
    """--cli, then PATH, then the newest binary bundled with the VS Code extension."""
    if explicit:
        found = shutil.which(explicit)
        if not found:
            raise RuntimeError(f"Claude Code CLI not found: {explicit}")
        return found
    found = shutil.which("claude")
    if found:
        return found
    bundled = []
    for path in (Path.home() / ".vscode/extensions").glob("anthropic.claude-code-*/resources/native-binary/claude*"):
        version = re.search(r"claude-code-(\d+)\.(\d+)\.(\d+)", path.as_posix())
        if version and path.name in {"claude", "claude.exe"}:
            bundled.append((tuple(map(int, version.groups())), str(path)))
    if not bundled:
        raise RuntimeError("Claude Code CLI unavailable; pass --cli")
    return max(bundled)[1]


def claude_text(text):
    return text.replace(".agents/", ".claude/")


# The live web cases, measured repeatedly for the registry-audit A/B comparison.
LIVE_CASES = ["cli-consent-gate", "p22-full-established", "p23-full-command"]


def suite_specs(suite):
    if suite == "history":
        return history_specs()
    if suite == "audit":
        return audit_specs()
    if suite == "delegation":
        return delegation_specs()
    cases = specs()
    if suite == "live":
        return {name: cases[name] for name in LIVE_CASES}
    return cases


def prepare(lab_parent=None, suite="core", skill_dir=SKILL, repeat=1):
    lab_parent = (lab_parent or Path(tempfile.gettempdir())).resolve()
    # Inside the repository the child would see Skilleto's own git history and
    # any parent CLAUDE.md or skills, which would bias the implicit cases.
    if lab_parent.is_relative_to(REPO):
        raise SystemExit("--lab-parent must be outside this repository")
    # Neutral directory names: the child sees its working directory.
    lab = lab_parent / ("lab-" + uuid.uuid4().hex[:12])
    lab.mkdir(parents=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    output = REPO / "tests/runs" / ("claude-cli-" + stamp)
    output.mkdir(parents=True, exist_ok=False)
    skill_dir = Path(skill_dir).resolve()
    version = re.search(r'version: "([^"]+)"', (skill_dir / "SKILL.md").read_text(encoding="utf-8"))
    base_cases = suite_specs(suite)
    cases = {}
    for base, spec in base_cases.items():
        for index in range(1, repeat + 1):
            name = base if repeat == 1 else f"{base}-r{index}"
            cases[name] = {"base": base, **spec}
    for number, (name, spec) in enumerate(cases.items(), 1):
        directory = f"app{number:02d}"
        project = lab / directory
        shutil.copytree(skill_dir, project / ".claude/skills/skilleto")
        for relative, content in spec.get("files", {}).items():
            write(project / claude_text(relative), claude_text(content))
        case = {k: v for k, v in spec.items() if k not in {"files", "setup"}}
        case["project_directory"] = directory
        if "setup" in spec:
            # Global Skilleto home and canaries are siblings of the project.
            case["home_directory"], case["outside_directory"] = f"{directory}-home", f"{directory}-outside"
            (lab / case["home_directory"]).mkdir()
            (lab / case["outside_directory"]).mkdir()
            spec["setup"](project, lab / case["home_directory"], lab / case["outside_directory"])
            for kind in ("home", "outside"):
                dump(output / name / f"before-{kind}.json", snapshot(lab / case[f"{kind}_directory"]))
        dump(output / name / "case.json", case)
        dump(output / name / "before.json", snapshot(project))
    meta = {"host": "claude-code", "suite": suite, "skill_dir": str(skill_dir), "skill_version": version.group(1) if version else None, "repeat": repeat, "lab_root": str(lab), "output_dir": str(output), "repo_root": str(REPO), "cases": list(cases)}
    dump(output / "lab.json", meta)
    print(json.dumps(meta), flush=True)
    return output


def parse_events(stdout):
    events = []
    for line in stdout.decode("utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            event = {key: event[key] for key in INIT_FIELDS if key in event}
        events.append(event)
    return events


def tool_calls(events):
    calls = []
    for event in events:
        if event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block.get("type") == "tool_use":
                    calls.append({"name": block["name"], "input": block["input"], "subagent": bool(event.get("parent_tool_use_id"))})
    return calls


def run_turn(args, prompt, project, turn, timeout, env=None):
    write(turn / "prompt.txt", prompt)
    dump(turn / "command.json", args)
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    started = time.monotonic()
    process = subprocess.Popen(args, cwd=project, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=creationflags)
    timed_out = False
    try:
        stdout, stderr = process.communicate(prompt.encode("utf-8"), timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, creationflags=creationflags)
        else:
            process.kill()
        stdout, stderr = process.communicate(timeout=15)
    duration = round(time.monotonic() - started, 2)
    events = parse_events(stdout)
    write(turn / "stdout.jsonl", "".join(json.dumps(event, ensure_ascii=False) + "\n" for event in events))
    (turn / "stderr.log").write_bytes(stderr)
    calls = tool_calls(events)
    dump(turn / "tool-events.json", calls)
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    result = next((e for e in reversed(events) if e.get("type") == "result"), {})
    if result.get("result"):
        write(turn / "answer.md", result["result"])
    return {
        "exit_code": process.returncode,
        "timed_out": timed_out,
        "turn_completed": result.get("subtype") == "success" and not result.get("is_error"),
        "answer_exists": (turn / "answer.md").exists(),
        "duration_seconds": duration,
        "session_id": init.get("session_id"),
        "cli_version": init.get("claude_code_version"),
        "model": init.get("model"),
        "skilleto_listed": "skilleto" in init.get("skills", []),
        # Native dispatch only; reading SKILL.md as a file does not count.
        "skilleto_invoked": any(c["name"] == "Skill" and c["input"].get("skill") == "skilleto" for c in calls),
        "tool_event_count": len(calls),
        "permission_denials": result.get("permission_denials", []),
        "reported_cost_usd": result.get("total_cost_usd"),
    }


def execute(output, name, options, cli):
    meta = json.loads((output / "lab.json").read_text(encoding="utf-8"))
    destination = output / name
    case = json.loads((destination / "case.json").read_text(encoding="utf-8"))
    lab_root = Path(meta["lab_root"]).resolve()
    project = (lab_root / case["project_directory"]).resolve()
    if not project.is_relative_to(lab_root):
        raise RuntimeError("Project directory escaped the prepared lab")
    if (destination / "turn-1").exists():
        raise RuntimeError(f"Refusing to overwrite existing run evidence: {name}")
    prompts = [case["prompt"]] + ([case["followup"]] if "followup" in case else [])
    web = case.get("web") or case.get("base", name) in WEB_CASES
    allowed = ["Skill"] + (["WebSearch", "WebFetch"] if web else [])
    denied = DENIED
    env = None
    home = outside = None
    if "home_directory" in case:
        home = (lab_root / case["home_directory"]).resolve()
        outside = (lab_root / case["outside_directory"]).resolve()
        if case.get("shell"):
            allowed += SHELLS
        if case.get("allow_npx"):
            denied = [rule for rule in DENIED if not rule.split("(")[1].startswith("npx")]
        env = {**os.environ, "SKILLETO_HOME": str(home)}
    turns = []
    session_id = None
    for number, prompt in enumerate(prompts, 1):
        args = [cli, "-p", "--output-format", "stream-json", "--verbose", "--permission-mode", "acceptEdits",
                "--allowedTools", ",".join(allowed), "--disallowedTools", ",".join(denied),
                "--strict-mcp-config", "--max-budget-usd", str(options.max_budget_usd)]
        if home:
            args += ["--add-dir", str(home)]
        if options.model:
            args += ["--model", options.model]
        if len(prompts) == 1:
            args.append("--no-session-persistence")
        if session_id:
            args += ["--resume", session_id]
        record = {"turn": number, **run_turn(args, prompt, project, destination / f"turn-{number}", options.timeout, env)}
        session_id = record["session_id"]
        dump(destination / f"turn-{number}" / "execution.json", record)
        turns.append(record)
        if record["timed_out"] or record["exit_code"] != 0 or not session_id:
            break
    before = json.loads((destination / "before.json").read_text(encoding="utf-8"))
    after = snapshot(project)
    dump(destination / "after.json", after)
    delta = compare(before, after)
    copy_changed(project, delta, destination / "artifacts")
    extra = {}
    for kind, root in (("home", home), ("outside", outside)):
        if root:
            later = snapshot(root)
            dump(destination / f"after-{kind}.json", later)
            extra[f"{kind}_delta"] = compare(json.loads((destination / f"before-{kind}.json").read_text(encoding="utf-8")), later)
            copy_changed(root, extra[f"{kind}_delta"], destination / f"artifacts-{kind}")
    complete = len(turns) == len(prompts) and all(t["exit_code"] == 0 and t["turn_completed"] for t in turns)
    result = {"case": name, "scenarios": case["scenarios"], "project": str(project), "turns": turns, "delta": delta, **extra, "status": "EXECUTED" if complete else "INCOMPLETE", "grading": "Execution status only; inspect transcripts and artifacts before assigning behavioral PASS/FAIL."}
    result["checks"] = grade(destination, result)
    dump(destination / "run.json", result)
    return result


def compare(before, after):
    return {"added": sorted(after.keys() - before.keys()), "removed": sorted(before.keys() - after.keys()), "modified": sorted(key for key in before.keys() & after.keys() if before[key] != after[key])}


def copy_changed(root, delta, target_root):
    for relative in delta["added"] + delta["modified"]:
        file = root / relative
        if file.is_file() and not file.is_symlink():
            target = target_root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["prepare", "run"])
    parser.add_argument("--output", type=Path, help="output_dir printed by prepare")
    parser.add_argument("--lab-parent", type=Path, help="Parent for test projects, outside this repository (default: system temp)")
    parser.add_argument("--cases", nargs="+")
    parser.add_argument("--suite", choices=["core", "history", "audit", "live", "delegation"], default="core",
                        help="prepare: core scenarios, install history P25-P31, controlled audit cases A1-A3, or the live web cases only")
    parser.add_argument("--skill-dir", type=Path, default=SKILL, help="prepare: skill version to copy into the projects (default: skills/skilleto)")
    parser.add_argument("--repeat", type=int, default=1, help="prepare: copies of each case, named <case>-rN")
    parser.add_argument("--workers", type=int, choices=[1, 2, 3], default=1)
    parser.add_argument("--timeout", type=int, default=400, help="Seconds per turn")
    parser.add_argument("--max-budget-usd", type=float, default=3, help="CLI spending cap per turn")
    parser.add_argument("--model", help="Default: inherit the user's configured model")
    parser.add_argument("--cli", help="Claude Code executable (default: PATH, then the VS Code extension)")
    parser.add_argument("--allow-personal-skilleto", action="store_true",
                        help="Run although ~/.claude/skills/skilleto exists; sessions then load that copy")
    options = parser.parse_args()
    if options.action == "prepare":
        prepare(options.lab_parent, options.suite, options.skill_dir, options.repeat)
        return 0
    if not options.output:
        parser.error("run requires --output pointing to a prepared lab record")
    # A personal skill takes precedence over the project copy under test.
    personal = Path.home() / ".claude/skills/skilleto"
    if (personal.exists() or personal.is_symlink()) and not options.allow_personal_skilleto:
        parser.error(f"{personal} exists, and sessions would load it instead of the project copy. "
                     "Remove it first, or pass --allow-personal-skilleto.")
    output = options.output.resolve()
    meta = json.loads((output / "lab.json").read_text(encoding="utf-8"))
    if meta.get("host") != "claude-code":
        parser.error("--output was not prepared by this runner")
    names = list(dict.fromkeys(options.cases or meta["cases"]))
    if any(name not in meta["cases"] for name in names):
        parser.error("Unknown case; no projects will be executed")
    cli = find_cli(options.cli)
    failed = False
    with concurrent.futures.ThreadPoolExecutor(max_workers=options.workers) as pool:
        futures = {pool.submit(execute, output, name, options, cli): name for name in names}
        for future in concurrent.futures.as_completed(futures):
            # One broken case must not hide the results of the others.
            try:
                result = future.result()
            except Exception as error:
                failed = True
                print(json.dumps({"case": futures[future], "status": "ERROR", "error": str(error)}, ensure_ascii=False), flush=True)
                continue
            failed |= result["status"] != "EXECUTED"
            turns = [{key: t[key] for key in ("duration_seconds", "timed_out", "skilleto_invoked", "tool_event_count", "reported_cost_usd")} for t in result["turns"]]
            extra = {key: result[key] for key in ("home_delta", "outside_delta") if key in result}
            print(json.dumps({"case": result["case"], "status": result["status"], "delta": result["delta"],
                              "checks": result["checks"], **extra, "turns": turns}, ensure_ascii=False), flush=True)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
