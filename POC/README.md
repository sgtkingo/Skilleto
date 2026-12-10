# Skilleto PoC

**The right skills, right when you need them.**

A single portable Agent Skill for Codex and Claude Code. The host checks its
existing capabilities, discovers skills.sh candidates only for a real gap,
reviews fit and risk, obtains any required authorization, installs into the
project, verifies availability and resumes the original task. `NO_INSTALL`
is an intended successful decision.

## Layout and design

```text
POC/
  docs/PLAN.md, DEPLOY.md        specification and deployment runbook
  skills/skilleto/SKILL.md      portable entrypoint (name + description)
  skills/skilleto/references/  workflow, discovery, matching, security, provisioning
  tests/                      fixed scenarios, inert fixtures and observed results
```

The plan's illustrative `skilleto-poc/` root is this repository's existing
`POC/`; planning documents stay in `docs/`. Only `SKILL.md` loads initially;
references are read as needed. There is no runtime script, MCP server, backend,
database, Skilleto npm package, paid API or mandatory `find-skills` dependency.
The MCP-backed MVP remains separate.

## Quick start

From the root of the target project, run the installer for your shell:

```sh
# macOS, Linux, WSL, Git Bash
curl -fsSL https://raw.githubusercontent.com/sgtkingo/Skilleto/main/POC/install.sh | sh
```

```powershell
# Windows PowerShell 5.1 or PowerShell 7
irm https://raw.githubusercontent.com/sgtkingo/Skilleto/main/POC/install.ps1 | iex
```

The installers ([install.sh](install.sh), [install.ps1](install.ps1)) download
the repository archive from GitHub and copy the **whole** `skills/skilleto/`
directory, references included. They need no npm, change nothing outside the
project and stop if the skill already exists. Nothing from the archive is
executed. Review them first if you prefer: download, read, then run the file.

| Variable | Values | Default |
| --- | --- | --- |
| `SKILLETO_HOST` | `claude` → `.claude/skills/skilleto/`, `codex` → `.agents/skills/skilleto/`, `both` | `claude` |
| `SKILLETO_REF` | Branch, tag or commit to install | `main` |

For example `curl -fsSL …/install.sh | SKILLETO_HOST=codex sh`, or in
PowerShell `$env:SKILLETO_HOST='codex'` before `irm … | iex`.

With Node.js, the third-party Skills CLI installs the same files into the
project and adds a `skills-lock.json`. It downloads and runs npm code:

```sh
npx skills add sgtkingo/Skilleto --skill skilleto -a claude-code
# Codex: ... -a codex
```

Manual copy of `POC/skills/skilleto/` also works; see [DEPLOY.md](docs/DEPLOY.md).
Start a new host session or refresh its skill inventory. Give the agent a task, then say:

```text
Použij Skilleto.
```

Or give an ordinary specialist task, such as:

```text
Prozkoumej tento repozitář a navrhni strategii property-based testování.
```

The host may choose Skilleto during planning or code inspection. Native
`$skilleto` (Codex) and `/skilleto` (Claude Code) are optional diagnostics.
Without task context, Skilleto asks for the objective only.

See [DEPLOY.md](docs/DEPLOY.md) for manual copy instructions, CLI installation
from a local checkout (source `./POC`, not `.`), verification and smoke tests.
Skilleto is not listed on skills.sh; the CLI installs it from GitHub directly.

## Guarantees and limits

Decisions are `NO_INSTALL`, `REUSE_EXISTING`, `RECOMMEND`, `INSTALL_APPROVED`
or `BLOCK`. Authorization, install success and session activation are separate.
Third-party CLI first execution may fetch/run npm code and requires consent;
candidate installation needs its own exact authorization or a prior narrow
policy. Project-local scope is mandatory. HIGH/UNKNOWN risks block acquisition;
MEDIUM requires verified mitigation and informed approval.

The instructions preserve host permissions; they cannot enforce sandboxing,
certify supply-chain integrity, or force model-selected invocation. Installing
files does not establish current-session availability. Offline/declined paths
continue with available tools. No automatic updates, global installation,
feedback service, composition or host configuration edits are included.

## Verification

[Scenarios](tests/scenarios.md) define P01–P24, including explicit/implicit
invocation and negative safety cases. [Results](tests/results.md) distinguish
actual runs, controlled simulations and `NOT_RUN`. Use the
[per-run worksheet](tests/results-template.md) for additional host testing.
The [native CLI runner](tests/NATIVE-CLI.md) creates fresh small projects and
copies the complete skill for reproducible Codex tests. The recorded run now
demonstrates explicit/implicit activation, an approved project installation
and native use of the installed skill. Its results retain the timeout and
unreproduced stale-inventory branch.
Full PoC acceptance requires observed native host behavior and approved real
provisioning; documentation and simulated decisions alone do not establish it.
