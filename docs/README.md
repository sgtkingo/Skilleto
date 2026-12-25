# Skilleto PoC

**Install Skilleto once. Keep skills project-local.**

A single portable Agent Skill for Codex and Claude Code. The host checks its
existing capabilities, discovers skills.sh candidates only for a real gap,
reviews fit and risk, obtains any required authorization, installs into the
project, verifies availability and resumes the original task. `NO_INSTALL`
is an intended successful decision.

## Layout and design

```text
skills/skilleto/SKILL.md       portable entrypoint (name + description)
skills/skilleto/references/    workflow, discovery, matching, security, provisioning, sync, history, delegation
install.sh, install.ps1        installers without Node.js
tools/install_security.py      optional user setup for Guard and SkillSpector
sdk/                          optional Python provider API, configuration and lifecycle
integrations/skill-guard/      reproducible host-aware Guard patch and integration tests
docs/PLAN.md, DEPLOY.md        specification and deployment runbook
docs/PROJECT.md                project vision
docs/mvp/                      plan for the MCP-backed MVP
tests/                         fixed scenarios, inert fixtures and observed results
```

The skill sits in `skills/`, where the Skills CLI looks by default. Before
0.4.0 everything lived in `POC/`. The plan's illustrative `skilleto-poc/` root
is this repository root. Only `SKILL.md` loads initially;
references are read as needed. Install history is kept as JSON Lines in
`<project>/.skilleto/history.jsonl` and `~/.skilleto/history.jsonl`
([history.md](../skills/skilleto/references/history.md)). There is no runtime script, MCP server, backend,
database, Skilleto npm package, paid API or mandatory `find-skills` dependency.
The MCP-backed MVP is only planned, in [mvp/PLAN.md](mvp/PLAN.md).

## Quick start

Install Skilleto once for your user. The `-g` flag applies to Skilleto itself.
Skills it acquires go only into the active project's agent directory. With
Node.js, the third-party [Skills CLI](https://github.com/vercel-labs/skills)
does it in one command; it downloads and runs npm code:

```sh
npx skills add sgtkingo/Skilleto --skill skilleto -g -a claude-code
# Other agents: -a codex, -a gemini-cli, -a grok (repeat -a for several)
```

It keeps one copy in `~/.agents/skills/skilleto/` and links it for agents with
their own folder. `npx skills check` reports updates. Teams that need their
own copy of Skilleto can omit `-g` when installing from the project root.

### Restore project skills

Commit [`.skilleto/skills.json`](../skills/skilleto/references/project-skills.md)
to share approved GitHub pins. In a new checkout, say *Skilleto, sync project
skills.* Skilleto checks the active host's project paths, reviews missing
pins and requests approval before installing. It never syncs on startup.
The host may still expose existing global skills.

### Without Node.js

The installers ([install.sh](../install.sh), [install.ps1](../install.ps1)) support
Claude Code and Codex:

```sh
# macOS, Linux, WSL, Git Bash
curl -fsSL https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.sh | sh
```

```powershell
# Windows PowerShell 5.1 or PowerShell 7
irm https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.ps1 | iex
```

They download the repository archive from GitHub and copy the **whole**
`skills/skilleto/` directory, references included, into your home directory.
By default they need no npm, change nothing outside the chosen scope and never replace
an existing skill unless asked. The default route executes nothing from the archive. Review
them first if you prefer: download, read, then run the file.

The [optional security tools](SECURITY-TOOLS.md) use a separate, checksum-verified
Python setup helper and pinned upstream sources. Enable checks in your user
configuration after setup. An ordinary update leaves the tools alone.

| Variable | Values | Default |
| --- | --- | --- |
| `SKILLETO_HOST` | `claude` → `.claude/skills/skilleto/`, `codex` → `.agents/skills/skilleto/`, `both` | `claude` |
| `SKILLETO_SCOPE` | Skilleto itself only. `global` for your user or `project` for the current directory | `global` |
| `SKILLETO_UPDATE` | `1` updates an existing install, `check` only reports what would change | off |
| `SKILLETO_FORCE` | `1` replaces a changed or untracked install, after a backup | off |
| `SKILLETO_REF` | Branch, tag or commit to install, 0.4.0 or later; for an older version use the installer from that version's `POC/` | `main` |
| `SKILLETO_SOURCE` | Local checkout or skill directory, instead of downloading | — |
| `SKILLETO_SECURITY` | User-wide setup of `skillspector` or `guard` (includes scanner, POSIX only) | `none` |

For example `curl -fsSL …/install.sh | SKILLETO_HOST=codex sh`, or in
PowerShell `$env:SKILLETO_HOST='codex'` before `irm … | iex`.

**Advanced option for a project copy of Skilleto.** Run the installer from the project
root with `SKILLETO_SCOPE=project`:

```sh
curl -fsSL https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.sh | SKILLETO_SCOPE=project sh
```

```powershell
$env:SKILLETO_SCOPE='project'; irm https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.ps1 | iex
```

### Updating

Skilleto never updates itself. To update, run the same command with
`SKILLETO_UPDATE=check` to see what would change, then `SKILLETO_UPDATE=1`
(add `SKILLETO_SCOPE=project` for a project install):

```sh
curl -fsSL https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.sh | SKILLETO_UPDATE=1 sh
```

```powershell
$env:SKILLETO_UPDATE='1'; irm https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.ps1 | iex
```

The installer prints the version change (from `metadata.version` in
`SKILL.md`) and every added, changed or removed file. The previous version
moves to `~/.claude/skilleto-backups/<time>/` (or `.agents/…`, and inside the
project for a project install), outside the skills folder so that the agent
does not load it.

Each install records file checksums in `.skilleto-sha256`. If the skill was
edited since, the update stops and lists the differences; `SKILLETO_FORCE=1`
replaces it after the same backup. A copy without that file, such as one from
an older installer, is adopted if it matches the new version exactly, and
otherwise needs `SKILLETO_FORCE=1` once. A skill installed as a link, for
example by the Skills CLI, is left to that tool.

**Updating Skilleto** leaves acquired skills in each project unchanged.
Avoid having both a global and a project copy of Skilleto, and
avoid mixing the Skills CLI with these installers for the same scope: the
agent may use either copy. The installer warns when it finds the other copy.

Manual copy of `skills/skilleto/` also works; see [DEPLOY.md](DEPLOY.md).
Start a new host session or refresh its skill inventory. Give the agent a task, then say:

```text
Use Skilleto.
```

Or give an ordinary specialist task, such as:

```text
Inspect this repository and propose a property-based testing strategy.
```

The host may choose Skilleto during planning or code inspection. Native
`$skilleto` (Codex) and `/skilleto` (Claude Code) are optional diagnostics.
Without task context, Skilleto asks for the objective only.

See [DEPLOY.md](DEPLOY.md) for manual copy instructions, CLI installation
from a local checkout, verification and smoke tests. The CLI installs
Skilleto from GitHub directly. Its
[skills.sh page](https://www.skills.sh/sgtkingo/skilleto/skilleto) shows the
security audits.

## Guarantees and limits

Decisions are `NO_INSTALL`, `REUSE_EXISTING`, `RECOMMEND`, `INSTALL_APPROVED`
or `BLOCK`. Authorization, install success and session activation are separate.
Third-party CLI first execution may fetch/run npm code and requires consent;
candidate installation needs its own exact authorization or a prior narrow
policy. Project-local scope is mandatory for acquired skills. HIGH/UNKNOWN risks block acquisition;
MEDIUM requires verified mitigation and informed approval.

Every install, failed attempt and uninstall is appended to the project and
global history ledgers. Skilleto uninstalls only skills its history attributes
to it, after approval of the exact paths and a backup in `.skilleto/backups/`.
Ledgers are treated as untrusted data: an entry pointing outside the project's
skill folders is ignored.

The instructions preserve host permissions; they cannot enforce sandboxing,
certify supply-chain integrity, or force model-selected invocation. Installing
files does not establish current-session availability. Offline/declined paths
continue with available tools. No automatic updates, global installation of acquired skills,
feedback service, composition or host configuration edits are included.

## Verification

[Scenarios](../tests/scenarios.md) include activation, safety, history and
project sync. Run `python tests/test_installers.py` for offline scope checks.
[Results](../tests/results.md) distinguish
actual runs, controlled simulations and `NOT_RUN`. Use the
[per-run worksheet](../tests/results-template.md) for additional host testing.
The [native CLI runner](../tests/NATIVE-CLI.md) creates fresh small projects and
copies the complete skill for reproducible Codex tests. The recorded run now
demonstrates explicit/implicit activation, an approved project installation
and native use of the installed skill. Its results retain the timeout and
unreproduced stale-inventory branch.
Full PoC acceptance requires observed native host behavior and approved real
provisioning; documentation and simulated decisions alone do not establish it.
