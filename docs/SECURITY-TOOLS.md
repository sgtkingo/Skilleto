# Optional security tools

The portable Skilleto skill works without either tool. Skilleto reviews
the candidate, checks registry audits, obtains consent and owns project
pins and history. The same [check procedure](../skills/skilleto/references/security-tools.md)
applies to Codex and Claude Code. The installer and any host enforcement
depend on the actual host.

| Environment | Standalone static scan | Guard check | Writer after Guard approval | Guard hooks |
| --- | --- | --- | --- | --- |
| Claude Code on Linux, macOS or WSL | Yes | Yes | `skill-gate` → `.claude/skills` | Optional |
| Codex on Linux, macOS or WSL | Yes | Yes | No Codex writer in 0.1.3 | None |
| Native Windows, either host | Yes, subject to native dependencies | Unsupported | No Guard route | None |

These are intended routes. See [verification](../tests/results.md) for what
has actually run. WSL means running both the agent and tools inside WSL.
Guard 0.1.3 uses POSIX locking. Its only installation target is Claude Code.
The [development adapter](../integrations/skill-guard/README.md) adds a
Codex writer, Windows support and reversible host-specific removal. It is
separate from this table and the pinned setup switches.

## Setup

Use the [installer switches](../README.md#install-with-a-security-tool)
in a trusted terminal. First review the installer and the
[optional setup helper](../tools/install_security.py). Both installers
check the helper's SHA-256 before invoking Python in isolated mode.
Use matching revisions. A checksum inside an installer assumes you trust
the installer itself.

| Option | Shell | PowerShell | Environment variable alternative |
| --- | --- | --- | --- |
| Skilleto only | no switch | no switch | `SKILLETO_SECURITY=none` |
| Plus static scanner | `--with-skillspector` | `-WithSkillSpector` | `SKILLETO_SECURITY=skillspector` |
| Plus Guard and its scanner | `--with-guard` | `-WithGuard` on POSIX | `SKILLETO_SECURITY=guard` |

Use only one selector. Setup is user-wide, once even with `SKILLETO_HOST=both`.
For project-only Skilleto use separately installed tools. With
`SKILLETO_UPDATE=check` the helper only reports destinations. It does not
download or build the security tools. Use `SKILLETO_SOURCE` pointing to a
full checkout to avoid a Skilleto download. The actual module install still
needs GitHub and Python dependency downloads.

Have Git, [uv](https://docs.astral.sh/uv/) and Python ready. POSIX needs
`python3.12` on PATH. Windows uses `python`, preferably 3.12 or 3.13 for
native dependencies. Setup does not install interpreters. It fetches:

- [NVIDIA/SkillSpector 2.13.9](https://github.com/NVIDIA/SkillSpector/tree/9af01233e8f77a83c230829787e243e56d5c24e7)
  at `9af01233e8f77a83c230829787e243e56d5c24e7` into
  `~/.local/share/skilleto/skillspector-2.13.9`. It builds the checkout
  in its own `.venv` using [uv sync](https://docs.astral.sh/uv/concepts/projects/sync/)
  with the frozen lock and no dev group. This executes package build
  code. Use the NVIDIA Git origin, never an unverified namesake package.
- For Guard, [MilJav11/skilleto-guard 0.1.3](https://github.com/MilJav11/skilleto-guard/tree/2b3422c78b3b2f088d8a5184fd9a0695f995b4fa)
  at `2b3422c78b3b2f088d8a5184fd9a0695f995b4fa`. Only the CLI, Python
  package, policy, license and checksum manifest go into
  `~/.local/share/skill-gate` (or `$XDG_DATA_HOME/skill-gate` under home).
  No competing skill, radar setup or hook registration.

On POSIX, expose `~/.local/bin` to the agent. On Windows the scanner is
`~/.local/share/skilleto/skillspector-2.13.9/.venv/Scripts/skillspector.exe`.
The installer does not change PATH. Check for shadowing before first use.
Existing tools and links are never overwritten, even with `SKILLETO_FORCE`.
Omit module switches to keep an existing installation or update Skilleto
alone. If a later Skilleto copy fails, successfully installed tools remain.

## Guard activation

`--with-guard`, `-WithGuard` and `SKILLETO_SECURITY=guard` install Guard and
select `security.provider = "skill_guard"` for both hosts. The helper uses
`~/.skilleto/config.json` or `$SKILLETO_HOME/config.json`. It checks the file
before downloading and updates it atomically after verifying both tools
and publishing their launchers. Failed setup and check mode leave policy
untouched. If copying Skilleto later fails, Guard remains installed and enabled.

The helper migrates supported v1 settings to v2 and preserves registry
preferences, scanner checks, audit policy and recovery mode. An explicit
`lifecycle.provider` of `native` becomes `auto` so Guard can own its writes.
Invalid, redirected or concurrently edited configurations stop setup.
No hooks are enabled. Default and scanner-only installs leave policy alone.

## Manual configuration

For an existing Guard installation, use [the user configuration](../README.md#optional-security-tools) or ask
Skilleto to change a setting. For example, to require the same Guard
check on both hosts and keep the default registry policy:

```json
{"v":2,"security":{"provider":"skill_guard","audit_fail":"block"}}
```

`security.checks.skillspector` controls **standalone** scanning. Guard includes its own
mandatory scan, even in this example. When both are enabled, Skilleto
consumes the Guard result once. Guard rechecks the content at install
time. Set `security.provider` to `passive_local` and standalone scanning to
false to disable the optional tools. The registry switch applies independently.
This cannot disable externally enforced hooks. Setting `audit_fail` to
`review` only affects registry findings.

Tool execution needs permission. Guard downloads the repository archive to
check a single pinned directory. The scanner uses `--no-llm` and may query
osv.dev about dependencies. Neither tool is a sandbox. Skilleto never
changes host settings. If you independently choose to enable Claude Code
hooks, review the [upstream limits](https://github.com/MilJav11/skilleto-guard#limits)
and permission prompts first.

## Ownership and recovery

The [manifest](../skills/skilleto/references/project-skills.md) describes
desired revisions on either host. Each writer owns its own lock. Native
installs belong to the Skills CLI. Guard can report them as untracked.
Use *Skilleto, audit project skills* to compare this with Skilleto's records.
Do not adopt or delete a copy just to clear that warning.

When removing a Guard-managed skill, Skilleto first backs up the current
files and verifies the copy. A previous backup in the Guard lock can cause
automatic restoration, so that case is deferred. Shared paths, concurrent
edits or uncertain ownership also stop removal. See [the removal procedure](../skills/skilleto/references/guard.md#guard-removal).

To retire the optional tools, first account for installed skills and remove
any separately enabled hooks following the [upstream instructions](https://github.com/MilJav11/skilleto-guard#uninstall-skill-gate).
Update your user policy. Remove only verified setup links and tool directories.
Keep project locks, history and recovery copies while they are still needed.
