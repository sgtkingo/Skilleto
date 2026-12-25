# Contributing to Skilleto

Thanks for helping. Skilleto is an early-stage project, and the most useful
contributions right now are reports of what agents actually do with it.

## Ways to help

- **Report a wrong decision.** Skilleto searched when it should not have,
  missed an existing skill, recommended a poor fit, or let a risky skill
  through. Use the *Wrong decision* issue form. These reports drive most
  changes to the skill.
- **Report a bug** in the installers, the history ledger, uninstall or the
  test runners.
- **Propose a feature or a new host.** Open an issue before larger work, so
  we can agree on the approach first.
- **Add a test scenario** to [tests/scenarios.md](tests/scenarios.md) for a
  case the suite does not cover yet.
- **Improve the docs.** Fixes to wording, examples and translations are welcome.

Security problems in Skilleto itself go through [SECURITY.md](SECURITY.md),
not a public issue.

## How the project is laid out

| Path | What it holds |
| --- | --- |
| [`skills/skilleto/SKILL.md`](skills/skilleto/SKILL.md) | The skill the agent loads: the workflow in brief |
| [`skills/skilleto/references/`](skills/skilleto/references/) | Detailed rules the skill reads when needed: discovery, matching, security policy, provisioning, history, delegation |
| [`install.sh`](install.sh), [`install.ps1`](install.ps1) | Installers that work without Node.js |
| [`tools/install_security.py`](tools/install_security.py) | Optional user setup for pinned security tools. Keep its LF SHA-256 in both installers in sync. |
| [`docs/`](docs/) | PoC overview, deployment runbook, project vision and plans |
| [`tests/`](tests/) | Scenarios, fixtures, native CLI runners and recorded results |

## Changing the skill

Skilleto is pure Markdown. The host agent does all the work, so every
sentence in the skill is an instruction that costs tokens and can change
behaviour. When you change it:

- **Keep it portable.** No scripts, MCP servers or package dependencies inside
  `skills/skilleto/`. It must work in Claude Code and Codex.
- **Keep it short.** Put detail in `references/` and link to it from the step
  that needs it. Say what to do, not why at length.
- **Never weaken a safeguard.** Consent before installing, explicit approval
  before overwriting or uninstalling, backups, treating fetched skills and
  ledgers as untrusted data, and blocking on failed audits by default are
  deliberate. A change that relaxes one needs an issue and a clear argument
  first.
- **Bump the version** in `metadata.version` of `SKILL.md`: minor for a change
  in behaviour, patch for wording that should not change behaviour.
  The maintainer tags each released version as `vX.Y.Z`; the README badge
  shows the latest tag.
- **Add or update a scenario** in [tests/scenarios.md](tests/scenarios.md) that
  shows the new behaviour, with the expected decision code.

## Testing

Run `python -m unittest discover -s tests -p 'test_*.py'` for offline
installer and report checks. The security setup tests simulate external
processes and never install packages or enable hooks.

Docs-only changes need no test run. For changes to the skill, describe how you
checked the behaviour in the pull request. The scenarios in
[tests/scenarios.md](tests/scenarios.md) can also be run by hand: give an agent
the prompt from a scenario and compare its decision and report.

The automated runners use only Python's standard library and the `claude` or
`codex` CLI. See [tests/NATIVE-CLI.md](tests/NATIVE-CLI.md):

```sh
python tests/run_claude_suite.py prepare
python tests/run_claude_suite.py run --output tests/runs/claude-cli-YYYYMMDD-HHMMSS --workers 3 --timeout 600
```

Before you run them:

- They start real agent sessions, which cost money with your own account.
  Pick the cases you need with `--cases`.
- Remove or rename a personal `~/.claude/skills/skilleto`, which would take
  precedence over the copy under test. The runner refuses to start otherwise.
- No case installs a third-party skill. The live cases fetch from skills.sh,
  the history cases may run a shell, and P25 runs `npx skills` to install a
  local fixture. Run those only if you accept that.

Run evidence in `tests/runs/` contains local paths and full agent transcripts.
Read it before you commit it, and never commit tokens, keys or private code.
Committing evidence is optional; a short summary in the pull request is enough.

## Pull requests

1. Fork the repository and create a branch from `main`.
2. Keep each pull request to one change. Small ones get reviewed faster.
3. Write commit subjects in the imperative, for example
   `Block audit fetches over plain HTTP`.
4. Fill in the pull request template, including what you tested.
5. A maintainer reviews every pull request. Expect questions on changes to the
   skill: wording that looks harmless can change what agents do.

By contributing, you agree that your contribution is licensed under the
[MIT License](LICENSE).

## Conduct

Everyone taking part in Skilleto's issues, discussions and pull requests
follows the [Code of Conduct](CODE_OF_CONDUCT.md).
