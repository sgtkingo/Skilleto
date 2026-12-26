# Project installs for Codex and Claude Code

**Draft for MilJav11** · Related to [Skilleto #2](https://github.com/sgtkingo/Skilleto/issues/2)

Your issue describes a conflict between two installers. When Skilleto copies
a skill itself, Guard's hooks may reject the write or Guard may see an
untracked copy. Removing that copy can hit the same conflict. This PR gives
Guard ownership of the entire project operation, from the first check to
archiving the user's last edit. Skilleto supplies the candidate, review,
consent and installation history.

**The main design decision is whether Guard should expose an explicit
project host and maintain independent lock entries for both agents.**
The proposed CLI works on its own. We can keep the optional Python adapter
on the Skilleto side if you prefer to maintain only the CLI contract.

## An example to review

A team wants the same pinned skill, `test`, in one checkout. Both users
approve the same source, revision and content. Guard installs two copies.

| Selected host | Directory | Key in `skill-gate.lock.json` |
| --- | --- | --- |
| `codex` | `.agents/skills/test` | `codex:test` |
| `claude-code` | `.claude/skills/test` | `claude-code:test` |

Someone adds notes to the Codex copy. On removal, Guard checks the approved
current hash and archives that directory, including the notes. Only the Codex
key is removed. Claude's copy stays active. The shared Skilleto pin remains
available for a fresh, reviewed install. The notes stay in the archive.

## What changes in Guard

1. **Check and approval.** `check` returns a digest of the findings. After
   approval, `install` rechecks the token, scanner, verdict and findings,
   including their locations and messages. A different finding needs a new
   review even if the verdict is still REVIEW. The explicit route rejects
   overrides, occupied targets, incomplete scans and a modified peer.
2. **Project writes.** `--host` selects a project directory. A staged tree
   is verified before promotion. The project lock records the install ID.
   `.skill-gate.write.lock` coordinates writers across caches. An interrupted
   lock save cannot justify deleting a directory that may contain user edits.
3. **Removal.** `backup` verifies a temporary copy first. Both modes rename
   the current tree to `.skilleto/backups/<id>-<name>` on the same filesystem.
   Only the rename is atomic. If the target was already missing, a separate
   `--forget-missing` operation can close its verified record without deleting
   files. Ledger failures after commit produce explicit warnings.
4. **Compatibility.** Guard lock v1 is deprecated. Guard reads v1 and early
   v2 bare Claude keys without rewriting the file. The next successful lock
   write saves all entries as `<host>:<name>`, including the default Claude
   workflow and user scope. The original owner and install method stay intact.
   Ambiguous aliases stop migration. Empty locks stay at v2. Upgrade all
   writers first because v1-only clients reject the entire v2 lock.
   Use full flags, including `--scope` and `--project`. This change adds
   no Codex hooks and leaves the POSIX installer intact.

## What stays in Skilleto

An ordinary Skilleto install defaults to `passive_local`. Choosing
`--with-guard` also enables `skill_guard` in Skilleto's user configuration
for both hosts after setup succeeds. The equivalent PowerShell and
environment options behave the same way. Skilleto owns this change.
Guard itself never edits Skilleto's settings or enables hooks during setup.
An explicit native writer becomes `auto` so the selected provider can
own new writes. Registry and recovery settings stay intact.

The host performs its own source review, configured registry checks and
consent. It reuses Guard's pinned SkillSpector evidence. The SDK keeps
the original receipt and private pending operation so an interrupted call
can be reconciled without repeating a write. Changing the default provider
does not transfer ownership of existing installs.

The switch still installs published Guard 0.1.3. Codex can use its checks,
but that release can only install skills for Claude Code.
This proposal needs the matching development adapter and CLI. The portable
Skilleto skill stays Markdown-only.

## Suggested review order

| Guard files | Decision to check |
| --- | --- |
| `docs/project-hosts.md`, `skill_gate/cli.py`, `skill_gate/state.py` | Are the host flags, lock migration and project-wide coordination acceptable? |
| `skill_gate/gate.py`, `tests/test_project_hosts.py` | Do approval, staging, rollback and archive handling preserve the user's edits? |
| `skill_gate/skilleto_plugin.py` | Should this optional SDK provider live here or in Skilleto? |
| `skill_gate/realio.py`, `scanner_pin.py`, `bin/skill-gate` | Does the Windows engine fit the platforms you want to support? |

## Reproduce the review

On the proposed Guard branch, run `python3.12 -m unittest tests.test_project_hosts -v`.
The focused tests need neither the SDK nor a live scanner. For the SDK and
real SkillSpector run, use the [reproduction guide](README.md#run-tests).
The [review notes](REVIEW.md) identify both revisions, fixes, verification
and remaining release checks. If you prefer incremental adoption, the
host and lock contract is the first decision to settle.
