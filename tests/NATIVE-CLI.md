# Running the native CLI suite

The test-only [run_codex_suite.py](run_codex_suite.py) uses Python's standard
library and the installed `codex` executable. It adds no Skilleto runtime,
MCP service or package dependency.

From this repository root in a normal terminal under the account that runs
Codex:

```powershell
python tests/run_codex_suite.py prepare --lab-parent .test-lab
```

The command prints a new `lab_root` and `output_dir`. Use that exact output
directory for the run, for example:

```powershell
python tests/run_codex_suite.py run --output tests/runs/native-cli-YYYYMMDD-HHMMSS --workers 2 --timeout 180
```

To select cases, append `--cases p01-explicit-edit p21-no-task`, using names
from the manifest. Every `prepare` creates fresh projects and copies the
whole skill. The runner refuses to overwrite an existing case result.
Use `--cases p35-sync-empty p36-sync-invalid` for the empty manifest and
unsafe path checks. Both prompts prohibit network access and npx.
Both hosts' core suites include `--cases g11-project-audit` for a local,
read-only audit with a missing pin and an untracked copy. Inspect tool
events too. Automated checks only cover observable markers and changes.
The recorded run contains 15 original cases and
four supplemental projects for live captured evidence, recovery and install
preflight, followed by two activation probes sharing the installation project.
Those probes use recorded `project_directory` and optional `resume_session`
fields instead of creating more projects.

On Windows, create and run the lab under the **same user account**. Directories
owned by a nested sandbox account can prevent the native CLI's sandbox setup.
The harness uses inherited directory permissions; it does not change ACLs or
disable the child sandbox.

Native sessions use `workspace-write`, approval policy `never`, and
`--no-daemon`. Ordinary cases are ephemeral. P17 preserves a session for an
actual second turn and consequently leaves normal CLI session history.
User model/configuration is inherited without persistent configuration edits.

Each case records exact prompts/argument arrays, native stdout JSONL, stderr,
final response, session IDs, duration, exit/timeout information, tool events,
before/after hashes and copies of changed files. Inspect source-loading evidence
and actual artifacts using [scenarios.md](scenarios.md). A completed native turn can
coexist with a launcher timeout while waiting for process/pipes to close;
report both.

No built-in test authorizes third-party package execution or skill installation.
Live queries and P09 need their own actual user consent. The
[recorded results](results.md) separate these actions from local fixtures
and synthetic failure recovery. A bounded prior discovery consent must not
be reused for additional live queries or installation.

## Functional and reporting checks

Both runners record execution status and two separate results under
`checks` in each `run.json`. The console prints the same results.

- `functional` checks core cases for activation when expected, required
  outputs or read-only behavior, unexpected discovery and changes to
  skill or metadata files. It checks search and write order for the
  full-search cases and consent probe. Other cases require manual review
  (`REVIEW`).
- `reporting` checks the final answer for one decision, mode and page
  budget after discovery, and audit markers. It checks individual names
  where tool requests identify an audit endpoint. An implicit miss has
  `functional: FAIL` and `reporting: N/A`. Incomplete turns get `NOT_RUN`.

These are structural checks. Review the content, page estimates, audit
evidence, authorization and actual side effects separately. An exit code
describes execution only. To recheck stored evidence without running agents
or changing the original results, pass one or more run directories.

```sh
python tests/report_checks.py tests/runs/native-cli-YYYYMMDD-HHMMSS
python tests/test_report_checks.py
```

For repeated runs, append `--repeat 3` to either runner's `prepare` command.
Select the resulting names with `--cases`, for example
`p18-implicit-planning-r1 p18-implicit-planning-r2 p18-implicit-planning-r3`.

## Claude Code

[run_claude_suite.py](run_claude_suite.py) runs the same cases through
`claude -p`. It finds the CLI on `PATH` or in the VS Code extension.

```powershell
python tests/run_claude_suite.py prepare
python tests/run_claude_suite.py run --output tests/runs/claude-cli-YYYYMMDD-HHMMSS --workers 3 --timeout 600
```

The install-history scenarios P25–P31 are a separate suite:
`python tests/run_claude_suite.py prepare --suite history`, then `run` as above.
Each case gets an isolated global ledger in a sibling directory, passed as
`SKILLETO_HOME` and `--add-dir`, and a sibling `outside` directory with canary
files. Changes to both are recorded next to the project's. These cases may
use Bash and PowerShell; P25 may also run `npx`, because its prompt carries
consent to install a local fixture skill. Run them only with that consent.

`--suite audit` prepares the controlled registry-audit cases A1–A3, and
`--suite live` only the three web cases. `--repeat N` makes N copies of each
case (`<case>-rN`), and `--skill-dir` copies another version of the skill, for
example one exported with `git archive`. [ab_report.py](ab_report.py) tabulates
time, cost, tokens, web use, audit fetches and decision codes per run.

Projects are created in the system temp directory, outside this repository, so
its git history cannot influence the sessions. The runner refuses to start
while `~/.claude/skills/skilleto` exists: a personal skill takes precedence
over the project copy under test. Remove it first, or pass
`--allow-personal-skilleto` and record that it was present. Every case consumes the user's
plan or API budget. Package runners are denied; only the consent probe, P22
and P23 get read-only web access. Evidence contains local paths and the names
of installed skills; review it before publishing.
