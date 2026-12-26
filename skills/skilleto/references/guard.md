# Guard-managed changes

Select the exact approved writer in [provisioning.md](provisioning.md).
The published Guard 0.1.3 CLI supports Claude Code project writes only.
Verify the [tool identity](security-tools.md#guard) and execution permission,
project root, ownership, real paths, lock and ledger before each operation.
Keep host prompts intact. Use literal, shell-quoted arguments and a plain
`skill-gate` invocation that resolves to the approved CLI.

## SDK provider

Only a trusted host with the reviewed `skill_guard` SDK adapter and matching
host-aware Guard build can use this route. Never infer support from the CLI
name. Current development base is `f023d29c3e99b98a6b81cce7b17d143efa913caa`
plus the separately reviewed Skilleto SDK patch. Do not fetch or apply code
during review. Retain all consent and [evidence requirements](security-tools.md).

For fresh project installs only, the adapter passes `--host codex` or
`--host claude-code`, `--install-id`, the approved `--expected-verdict`
and `--expected-findings`. A changed finding requires fresh review. It checks the
exact tree, pinned scanner, lock, host and target. A sibling copy is allowed
only with separate matching host evidence and identical pinned content.
Codex owns `.agents/skills/<name>` under the key `codex:<name>`. Claude Code
owns `.claude/skills/<name>` under `claude-code:<name>`. No shared links or replacements.

Disclose the project mutex `.skill-gate.write.lock` and lock migration.
**Guard lock v1 is deprecated.** Reading v1 or early v2 leaves the file
untouched. Guard qualifies old Claude keys on the next approved lock write.
Reject ambiguous aliases. Earlier clients refuse the entire v2 lock, which
stays at v2 even when empty. Require matching project protocol 2 and
preserve the original installer, scanner evidence and history.

For removal, use the original SDK provider and recovery mode from both
histories. Review the current tree including edits, verify its lock and retain
the pin. Show the backup location before consent. Guard checks the expected
current tree and lock entry while holding its lock, then moves the directory
to `.skilleto/backups/<id>-<name>` on the same filesystem. `backup` first
checks an independent temporary copy. `atomic` skips this extra copy.
Only the directory rename is atomic. If any step fails inspect disk, lock,
ledger and histories before proceeding. Reinstall through fresh review
and consent from the pin. Recover personal edits separately from the archive.
Report `ledger_write_failed`, `ledger_unverified` and `pin_unverified`
as committed changes that need inspection. For a missing directory or a
pending operation use [SDK recovery](history.md#sdk-recovery).
Never use the legacy commands below for SDK-managed entries.

## Guard installation (Claude Code)

Require [Guard evidence](security-tools.md) for the identical source,
directory, name and commit. Allow a new directory only. Reject an occupied
target, other host collision or existing lock key, including stale entries.
Preflight and disclose project `skill-gate.lock.json` and `skills-ledger.md`
as well as cache and network effects. Reject linked state files, invalid
locks or paths and unverified ownership. Do not write Guard's files yourself.

```text
skill-gate install <owner/repo>@<sha> --skill <name> --path <directory> --scope project --project <absolute-root> --token <token>
```

Run one plain command. Append `--accept-review` only for a reviewed REVIEW
after informed approval. Never use `--override`, `adopt`, `enable` or
user scope. Require exit 0. Match the JSON result and project lock to the
check (source, SHA, name, skill path, tree hash, scanner, verdict), exact
target, project scope and expected `accept_review`. Expect no override or
prior backup. Check the Guard ledger delta. Return to [disk and session verification](provisioning.md#verify-disk-and-session-separately).

## Guard removal

For the SDK build follow [SDK provider](#sdk-provider) above.

Guard 0.1.3 can restore a predecessor when uninstalling. That backup
does not preserve the current files. Apply [history steps 1–3](history.md#uninstalling), including the
manifest decision, and require all of these conditions:

1. A valid active Guard install, matching trusted CLI and authorization,
   exclusive use of the target and a valid project lock. Match name, path,
   scope, source, skill path, SHA and tree hash with the record. Require
   `backup: null`, no override and no local/adopted source. Stop for
   ambiguous, shared, linked, partial or conflicting state.
2. Show every change and the exact command, including the Guard ledger
   append. After explicit approval, copy the **current** directory including
   user edits to the agreed fresh project backup. Verify the backup path
   stays under the project and has no links or junctions. Preserve file modes.
   Save relevant lock evidence and the manifest before any approved edit.
   Compare the complete backup with the source by relative names and hashes.
   Require a quiet workspace. Recheck files against the approved snapshot,
   lock and manifest immediately before execution. If anything changed, the
   backup cannot be verified or the host denies it, keep the files and stop.
3. Run only `skill-gate uninstall <name> --scope project --project <absolute-root>`.
   Require exit 0 and matching JSON name, scope and `restored_backup: false`.
   Verify directory and lock key gone, unrelated entries intact, expected
   ledger append and no other changes. Apply only the agreed manifest edit,
   then [history step 5](history.md#uninstalling). Keep the verified backup.
4. On failure or unexpected restoration retain the backup, report the exact
   delta and stop. No direct writes into protected paths, automatic retries
   or false uninstall events. Guard 0.1.3 cannot atomically compare the
   current hash and remove. If concurrent changes are possible, defer removal.
