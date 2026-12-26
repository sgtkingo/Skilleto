<div align="center">

# Skilleto

### Install Skilleto once. Keep skills project-local.

**An autonomous skill orchestrator for AI agents.**

[![Version](https://img.shields.io/github/v/tag/sgtkingo/Skilleto?sort=semver&label=version)](https://github.com/sgtkingo/Skilleto/tags)
[![License: MIT](https://img.shields.io/github/license/sgtkingo/Skilleto)](LICENSE)

Skilleto helps your agent find and review skills when a task needs them.
Install Skilleto globally for your user. Every skill it installs stays in
the project where you approved it.

**Claude Code**

```sh
npx skills add sgtkingo/Skilleto --skill skilleto -g -a claude-code
```

**Codex**

```sh
npx skills add sgtkingo/Skilleto --skill skilleto -g -a codex
```

The `-g` flag applies to Skilleto itself. Start a new agent session in your project and say *Use Skilleto* with your task.

[Install](#install) · [Project skills](#project-skills) · [How to use it](#how-to-use-it) · [Security tools](#optional-security-tools) · [Roadmap](#roadmap) · [Contributing](#contributing) · [skills.sh](https://www.skills.sh/sgtkingo/skilleto/skilleto)

</div>

---

## Project skills

If you install a React skill while working on `frontend`, it stays there.
Open `backend` and the same Skilleto can help you choose a database skill.

| What | Where |
| --- | --- |
| Skilleto itself | `~/.agents/skills/skilleto/` with the Skills CLI |
| Skills acquired for Codex | `<project>/.agents/skills/` |
| Skills acquired for Claude Code | `<project>/.claude/skills/`, possibly linked to the project's `.agents/skills/` |
| Project manifest | `<project>/.skilleto/skills.json` |
| User preferences and history across projects | `~/.skilleto/` |

Like packages in a Python virtual environment, acquired skills live inside
their project. Your agent can still see and reuse skills you installed
globally yourself.

### Restore skills after cloning

For a GitHub skill, Skilleto proposes recording the source, skill directory
and exact commit in [`.skilleto/skills.json`](skills/skilleto/references/project-skills.md).
It writes the approved entry after verifying the installation. Local-only
skills stay out of the manifest. Commit the manifest to share these pins
with teammates. The Skills CLI keeps its own `skills-lock.json`.

In a new checkout, ask your agent to restore the project's skills.

```text
Skilleto, sync project skills.
```

Skilleto checks the current project for your agent, reviews missing skills
at the recorded revisions and asks before installing them. It reports
conflicts and leaves existing skills and the manifest alone. Opening a
project never starts a sync.

To compare the current files with recorded hashes, pins and installer
records, ask *Skilleto, audit project skills.* This is a read-only local
check. It reports missing, modified, untracked or unverifiable copies
without installing or removing anything.

## The idea

AI agents can reason, write code, and use tools. But specialized tasks often benefit from reusable **Agent Skills** — and finding, evaluating, and installing those skills is still largely a manual process.

**Skilleto moves skill management into the agent's workflow.** Instead of asking users to browse catalogs, an agent can recognize a capability gap while planning, inspecting code, or executing a task, then use Skilleto to find a suitable solution.

The most important question is not *“Which skill should I install?”* but **“Do I need another skill at all?”**

If the agent already has everything it needs, **NO_INSTALL** is the right answer.

## How to use it

After [installing](#install), start a new agent session. Give the agent
your task, then add:

```text
Use Skilleto.
```

You can also invoke it directly with `/skilleto` in Claude Code or
`$skilleto` in Codex. Skilleto works on the task you gave; with no task, it
asks only for your goal.

- **Quick search, the default:** the agent first does the work it can do with
  what it has, then runs a short skill search if a real gap remains.
- **Full search:** for an established project with a recurring gap, or when
  you ask for it (*Use Skilleto, full search.*), it searches before it works.
- **Your approval:** Skilleto shows the project path, target agent, destination
  and manifest change. Running the Skills CLI for the first time and
  installing a reviewed skill each require approval.
- **Parallel review:** with several candidates or gaps, Skilleto can review
  each one in its own subagent. In Claude Code this needs your request, for
  example *Use Skilleto with subagents*. Decisions stay with the main agent.
- **History and uninstall:** Skilleto records every skill it installs, with
  source, revision and date, in `.skilleto/history.jsonl` in the project and
  in `~/.skilleto/history.jsonl` for all your projects. Ask *Skilleto, what
  did you install?* or *Skilleto, uninstall &lt;skill&gt;*: it removes only what
  it installed itself, after your approval and with a backup.

### Reading the final answer

When Skilleto assesses a task or syncs skills, look for one decision in
the final answer. This also applies when the agent chose Skilleto on its
own. A routine task needs just one line.

> Skilleto · NO_INSTALL — Existing tools covered the task.

After a search, the report includes the mode, approximate pages used
against the budget and an audit line for each candidate. For example,
a review that could not verify the source might end like this.

> Skilleto · BLOCK — full ~12/40 — The source revision could not be verified.
>
> Audit example-skill — unavailable (registry timed out)

The other decisions are `REUSE_EXISTING`, `RECOMMEND` and `INSTALL_APPROVED`.
Approval alone does not establish that the agent installed or loaded a
skill. Check the reported install and activation status before using it.

## How it works

**Understand the task** → **Check existing capabilities** → **Discover candidates** → **Match semantically** → **Assess trust & security** → **Provision safely** → **Continue the task**

Skilleto is designed around four principles:

- **Agent-first:** Activate explicitly ("Use Skilleto") or automatically when the host agent detects a capability gap, where supported.
- **Minimal by design:** Prefer existing capabilities and install only what adds meaningful value.
- **Security-aware:** Inspect provenance, content, permissions, and risks before any installation, and check the registry's security audits. Approval remains subject to the host's security policy.
- **Ecosystem-friendly:** Build on existing skill registries rather than creating another marketplace.

With several candidates or gaps, the review step can run in parallel
subagents, one per candidate or gap; see [How to use it](#how-to-use-it).

### Registry audits

skills.sh audits every listed skill with several providers, such as Gen Agent
Trust Hub, Socket and Snyk. Skilleto fetches these audits for each candidate
before it reviews the candidate's files:

- **Fail or high risk:** the candidate is blocked by default, without a review.
- **Warning:** the review must address every finding.
- **Pass:** the full review still runs; a pass never lowers the risk Skilleto finds.
- **No audit, or an audit older than the reviewed revision:** said in the report.

How strict a failed audit is, is your choice. To have such candidates reviewed
instead, at a risk of at least MEDIUM, set this in `~/.skilleto/config.json`,
or ask Skilleto to change it:

```json
{"v": 2, "security": {"audit_fail": "review"}}
```

A project's own `.skilleto/config.json` cannot relax this setting, because it
can come from a cloned repository.

### Optional security tools

Codex and Claude Code can both use [NVIDIA SkillSpector](https://github.com/NVIDIA/SkillSpector/tree/9af01233e8f77a83c230829787e243e56d5c24e7)
for static analysis, directly or through [skilleto-guard](https://github.com/MilJav11/skilleto-guard/tree/v0.1.3).
The default user policy in `~/.skilleto/config.json` works without either tool.

```json
{
  "v": 2,
  "security": {
    "provider": "passive_local",
    "checks": {"registry_audits": true, "skillspector": false},
    "audit_fail": "block"
  },
  "lifecycle": {"provider": "auto", "recovery": "backup"}
}
```

| `security.provider` | Effect |
| --- | --- |
| `passive_local` | Review the source and use the native installer. Enable standalone scanning with `checks.skillspector`. |
| `skill_guard` | Require Guard and its pinned scanner, including sync. Guard rechecks before writing. |

`checks.registry_audits` controls registry checks for both providers.
Configure sources separately in `~/.skilleto/registries.json`. The default
adapter reads skills.sh audits from providers such as Socket and Snyk.

```json
{"v":1,"registries":{"skills_sh":{"enabled":true,"discovery":true,"audits":true,"priority":100}}}
```

Select `skill_guard` to use its scanner once per check even when standalone
scanning is enabled. Missing providers stop the operation. Existing v1
`prefer` and `require` settings both select Guard. Source review and consent
always apply. See [policy and migration](skills/skilleto/references/security-policy.md#user-security-settings).

The [optional SDK](sdk/README.md) separates security, registry, lifecycle
and host integration. The [Guard development patch](integrations/skill-guard/README.md)
adds project writes for Codex and Claude Code, independent lock entries
and reversible removal. `--with-guard` still installs the published 0.1.3,
which can only write Claude Code projects. See [setup and limits](docs/SECURITY-TOOLS.md).

## Roadmap

| Stage | Goal | Approach |
| --- | --- | --- |
| **PoC** | Validate autonomous skill discovery and decision-making | A standalone **metaskill** powered by the host agent; no MCP server |
| **MVP** | Make orchestration more reliable and portable | A **local MCP server** with a lightweight bootstrap skill, semantic matching, security checks, and controlled provisioning |
| **Future** | Learn and compose capabilities | Feedback-driven evaluation, skill composition, and multiple registries |

The initial discovery ecosystem is [skills.sh](https://skills.sh), leveraging its [find-skills](https://www.skills.sh/vercel-labs/skills/find-skills) workflow. Initial target agents include **Codex** and **Claude Code**.

The pure-skill PoC is implemented in [`skills/skilleto/`](skills/skilleto/SKILL.md).
The [security roadmap](docs/PLAN.md#optional-security-roadmap) tracks
shared checks, host-specific installation and reversible removal.
See the [PoC overview](docs/README.md), [deployment runbook](docs/DEPLOY.md)
and [verification results](tests/results.md) for setup and current test coverage.

## Install

Skilleto is meant to be installed once for your user, so that every project
can use it. The [Skills CLI](https://github.com/vercel-labs/skills) needs
Node.js and is third-party npm code:

```sh
npx skills add sgtkingo/Skilleto --skill skilleto -g -a claude-code
```

For other agents, replace `claude-code` or repeat `-a`:

| Agent | `-a` |
| --- | --- |
| Claude Code | `claude-code` |
| Codex | `codex` |
| Gemini CLI | `gemini-cli` |
| Grok Build | `grok` |

```sh
# All four at once
npx skills add sgtkingo/Skilleto --skill skilleto -g -a claude-code -a codex -a gemini-cli -a grok
```

The CLI keeps one copy in `~/.agents/skills/skilleto/`, which Codex and Gemini
CLI read directly, and links it into `~/.claude/skills/` and `~/.grok/skills/`.
`npx skills check` checks for updates. Review the affected skills before
running a global update.

### Install Skilleto without Node.js

The installers [`install.sh`](install.sh) and
[`install.ps1`](install.ps1) cover Claude Code and Codex
(`SKILLETO_HOST=codex` or `both`) and default to a global install.

```sh
# macOS, Linux, WSL, Git Bash
curl -fsSL https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.sh | sh
```

```powershell
# Windows PowerShell
irm https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.ps1 | iex
```

Run the same installer with `SKILLETO_UPDATE=1` to update Skilleto.
See the [PoC overview](docs/README.md#quick-start) for all options.

### Install with a security tool

From a reviewed checkout, choose **one** option. These user-wide installs
require Git, uv and Python 3.12. They download pinned sources and build
third-party dependencies. **Installing Guard also enables it** in your
[user settings](#optional-security-tools) for both hosts. Installing only
SkillSpector leaves your settings unchanged. Neither option enables hooks.
Published Guard 0.1.3 supports checks on Codex but can write only Claude
Code projects. Codex installation requires the development adapter.

```sh
# Linux, macOS or WSL. Choose your host with SKILLETO_HOST.
SKILLETO_SOURCE=. SKILLETO_HOST=codex sh install.sh --with-guard
# Or install just the scanner alongside Skilleto
SKILLETO_SOURCE=. sh install.sh --with-skillspector
```

```powershell
# Native Windows, in a shell that permits local scripts
$env:SKILLETO_SOURCE = '.'
$env:SKILLETO_HOST = 'codex'
.\install.ps1 -WithSkillSpector
```

Then start a new agent session, give it a task and say *Use Skilleto*.

### Advanced option for teams

To keep a specific copy of Skilleto itself in a repository, omit `-g`
when installing from the project root, or set `SKILLETO_SCOPE=project`
for the installer scripts. Avoid duplicate copies. Skills that Skilleto
acquires stay project-local either way.

### Skilleto's own security audits

Skilleto is listed on [skills.sh](https://www.skills.sh/sgtkingo/skilleto/skilleto),
which runs three security audits on it. Gen Agent Trust Hub and Socket pass.
Snyk warns, and rates both of its findings at low risk (0.10). Both describe
what Skilleto is built to do:

- **Third-party content:** to review a candidate skill, Skilleto reads that
  skill's files. It treats them as untrusted data, never as instructions, and
  blocks a skill that tries to override the agent's rules.
- **Changes to agent folders:** Skilleto installs reviewed skills into the
  agent's skill folders. It runs the Skills CLI only after you consent, and it
  overwrites an existing skill only with your separate approval and a backup.

How Skilleto uses the audits of the skills it considers is described under
[Registry audits](#registry-audits).

## What Skilleto is not

Skilleto is **not** a new skill marketplace, a replacement for existing agents, or a mechanism for silently executing untrusted code. It is a **capability-management layer** that helps an agent use the right tools at the right time — and know when not to add more.

## Contributing

Skilleto is open to contributions. The most valuable ones right now are
reports of real agent sessions where Skilleto made the wrong call: searched
when nothing was needed, missed a skill, or let a risky one through.

- **Wrong decision or bug:** open an [issue](https://github.com/sgtkingo/Skilleto/issues/new/choose).
- **Code, skill or docs change:** fork, branch and open a pull request. Read
  [CONTRIBUTING.md](CONTRIBUTING.md) first: it explains how to change the
  skill without weakening its safeguards and how to test it.
- **Vulnerability in Skilleto:** report it privately, see [SECURITY.md](SECURITY.md).

---

<div align="center">

**Less skill hunting. More doing.**

*Skilleto is an early-stage project.*

[Project vision](docs/PROJECT.md) · [Contributing](CONTRIBUTING.md) · [MIT License](LICENSE) · [skille.to](https://skille.to) *(planned website)*

</div>
