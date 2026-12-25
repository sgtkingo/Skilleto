# Draft PR for skilleto-guard · Support project installs for Codex and Claude Code

**For MilJav11 · Design feedback requested · Changes required before merge**

Thanks for proposing the integration in [Skilleto #2](https://github.com/sgtkingo/Skilleto/issues/2). You pointed out that Claude Code hooks can correctly reject Skilleto's installer and its attempts to remove or restore files. A separate install can also show up as untracked in Guard. We want Guard to own every write it authorizes, including removal.

Your original Markdown proposal covers the basic handoff to the existing Claude Code CLI. **We'd like your feedback on adding an explicit project host to Guard.** That would let Skilleto use the same check, approval and install flow for Codex. The prototype also explores archiving edited files and running on Windows. Those pieces can be reviewed and released separately.

**Review target** · [MilJav11/skilleto-guard at f023d29](https://github.com/MilJav11/skilleto-guard/tree/f023d29c3e99b98a6b81cce7b17d143efa913caa) with the [proposed patch](guard-sdk.patch). This is a local draft. The released Guard 0.1.3 and Skilleto's regular `--with-guard` installer are unchanged.

## What a user gains

Imagine a team using Codex and Claude Code in one checkout. Both need the same reviewed skill, `clean`. Each host can install its own copy from the same commit, with its own approval. Guard can list and audit both.

| Host | Project directory | Proposed key in `skill-gate.lock.json` |
| --- | --- | --- |
| Codex | `.agents/skills/clean` | `codex:clean` |
| Claude Code | `.claude/skills/clean` | `clean` |

If someone adds notes to the Codex copy and then removes it, Guard archives the current directory, including the notes. The Claude copy stays installed. Skilleto retains the shared revision pin so the team can request a fresh, reviewed install later. Personal edits remain in the archive.

The second copy is allowed only when the first is host-managed and its source, revision, skill path and actual content match. A legacy copy, a modified peer or an occupied destination stops the operation.

## Where the responsibilities sit

1. **Skilleto selects the route.** The default is `passive_local`. The user explicitly selects `skill_guard`. Finding an executable on PATH cannot opt a user in. Skilleto still reviews source, applies configured registry audits and obtains consent. A missing or failed Guard stops this route.
2. **Guard checks the exact candidate.** Guard resolves the pinned source, quarantines it, runs its rules and SkillSpector, and returns JSON. Skilleto validates the identity, tree, scanner and verdict. It reuses that scanner evidence. Either side can block. An unresolved REVIEW stops the install.
3. **Guard writes after approval.** The adapter supplies the selected host, project, proof and expected verdict. Guard repeats the check before promoting the staged copy. The explicit host route disallows overrides, replacements and user scope. Host permission prompts still apply. The patch adds no Codex hooks.
4. **Each side keeps its records.** Guard owns the project lock and `skills-ledger.md`. Skilleto owns its optional project pin and both histories. On removal, Skilleto looks up the original writer even if the user has since changed the default provider.

The SDK adapter is an optional Python module. Guard's CLI can run without the SDK. The portable Skilleto skill remains Markdown-only. We can maintain the adapter on the Skilleto side if you prefer a CLI-only boundary in Guard.

## What to inspect in the patch

| Guard files | Review focus |
| --- | --- |
| `skill_gate/cli.py`, `state.py`, `gate.py` | Project-only `--host`, lock keys, collision checks, `--expected-verdict` and staged installation |
| `skill_gate/gate.py`, especially `_archive_project` | Compare the approved tree and lock entry under Guard's lock. Move the current directory to `.skilleto/backups/<id>-<name>` and remove only its key |
| `skill_gate/skilleto_plugin.py` | Optional provider, CLI result checks and handoff to Skilleto SDK v1 |
| `bin/skill-gate`, `realio.py`, `scanner_pin.py`, `state.py` | Windows path handling, scanner JSON capture, virtual environment metadata and file locking |
| `tests/test_project_hosts.py` | Independent copies, refused writes, changed files, lock-save rollback and archive conflicts |

Both recovery modes require a same-filesystem rename. `backup` first verifies a temporary copy. `atomic` skips that extra copy. **Only the directory rename is atomic.** The lock, ledger and Skilleto history are separate writes. Automatic restoration of an older copy is outside this proposal.

## What still needs work

Claude Code's technical review recommended **request changes**. We reproduced the main failure cases with disposable fixtures. These are open items in this patch.

| Priority | Observed behavior | Proposed resolution |
| --- | --- | --- |
| Before merge · both projects | Updating the adapter version or scanner pin makes a prior install fail ownership checks. | Preserve historical installer and scanner evidence. Validate compatible historical receipts separately from current policy for new installs. Test upgrades across both changes. |
| Before merge · Guard | The new path checks refuse legacy user installs when a trusted data root is redirected. | Agree which base directories may be resolved once. Keep rejecting redirection below those bases and linked state files. Test on POSIX and Windows. |
| Before merge · both projects | A ledger failure after a successful directory and lock update leaves SDK history inconsistent. An existing empty ledger also triggers this. | Report the committed state explicitly, preserve diagnostics and provide a way to reconcile the records without repeating the write. |
| Before release · Guard | The previous CLI recognizes the new Claude entry under its old key and can proceed to recursive removal without archiving edits. | Choose a format or version older writers refuse. Test old and new clients against the same project before shipping. |
| Before release · both projects | A missing directory or relocated checkout can leave an entry that prevents reinstallation. | Define an approved way to reconcile a missing entry without deleting files or trusting a path copied from another checkout. |

The [technical review notes](REVIEW.md) distinguish reproduced cases, static findings and remaining test gaps.

## How to evaluate it

In a fresh Guard checkout at the base above, set `PATCH` to the absolute path of the supplied diff. With Python 3.12+, run the focused tests from the Guard repository root.

```sh
git apply --check "$PATCH"
git apply "$PATCH"
python3.12 -m unittest tests.test_project_hosts -v
```

These six tests use local fixtures and require neither the SDK nor a live scanner. For the cross-repository tests, see the [reproduction guide](README.md#run-tests). The Windows run passed all 45 Skilleto tests, including eight integration tests with the real pinned scanner available. The targeted Guard run reported 97 tests with six skips. GitHub archives and registry responses were local fixtures. Native agent sessions, hook enforcement and POSIX execution still need verification.

## Suggested first decision

Would you accept a small first PR for **explicit host selection, independent project records and their tests**? We'd agree on the lock format and safe handling by older clients first. We can then review archival and recovery, Windows support and the SDK adapter separately. This keeps the original Markdown integration available even if you prefer to take only the CLI changes.
