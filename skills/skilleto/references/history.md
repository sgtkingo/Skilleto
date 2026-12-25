# Install history and uninstallation

Skilleto remembers what it installed, where and when, so that it can list
those skills later and remove them on request. Each event is recorded twice:

| Ledger | Path | Paths inside it |
| --- | --- | --- |
| Project | `<project>/.skilleto/history.jsonl` | Relative to the project root |
| Global | `~/.skilleto/history.jsonl` (`$HOME\.skilleto\` on Windows), or `$SKILLETO_HOME/history.jsonl` when that variable is set | Relative to `project`, which is absolute |

The project ledger travels with the project; the owner decides whether to
commit it. The global ledger lists project installs across all projects.
It does not make skills available globally. Use the
[project manifest](project-skills.md) for sync. Read neither ledger during
routine work: only for history, audit or uninstall requests, or for the exact name
during the collision check in [provisioning.md](provisioning.md).

## SDK recovery

The optional Guard SDK keeps an intent and a persistent operation lock in
`pending/` beside the global history. Never delete or edit them by hand.
After interruption, call `Core.reconcile(request, approve=...)` with the
original project, host and pin. Show the observed state and request approval.
It can close an uncommitted intent, complete missing history lines or record
an interrupted removal with a verified archive as `failed`. It cannot
repeat the install or restore files. Report changed content, a missing pin
or an unverified Guard ledger. Preserve the archive for manual recovery.

If a verified lock and both histories still identify a missing directory,
use a separate approval for `Core.forget_missing(receipt, approve=...)`.
It closes the entry with a `forget` event, leaving files and the pin alone.
Stop on ambiguous evidence, changed backups or a relocated project.

## Record format

One JSON object per line, UTF-8 without BOM, LF. Append only: never rewrite,
reorder or delete lines; a correction is a new event. Build each line with a
JSON serializer (`ConvertTo-Json -Compress`, `jq -c`, `node`), never by
pasting fetched text into a string. Timestamps are UTC ISO 8601.

```json
{"v":1,"id":"20261212T140300Z-pbt-python","ts":"2026-12-12T14:03:00Z","event":"install","skill":"pbt-python","source":"owner/repo","skill_path":"skills/pbt-python","revision":"<full commit>","listing":"https://www.skills.sh/owner/repo/pbt-python","host":"claude-code","scope":"project","project":"D:/work/app","paths":[{"path":".agents/skills/pbt-python","type":"dir"},{"path":".claude/skills/pbt-python","type":"link","target":".agents/skills/pbt-python"}],"files":{".agents/skills/pbt-python/SKILL.md":"<sha256>"},"lock":{"file":"skills-lock.json","key":"pbt-python"},"risk":"LOW","authorization":"user approved exact install in session","skilleto":"0.5.0"}
```

- `event`: `install`, `failed` or `uninstall`. `failed` adds `"left"`: paths
  that recovery could not remove. `uninstall` adds `"install_id"` and
  `"backup"`, and lists in `paths` what it actually removed.
- `paths` and `files` come from the verified pre/post-install delta, not from
  the plan. List only what this install created; a pre-existing shared
  directory is not its path.
- `scope` is `project` in this PoC; `global` is reserved.
- `audits` (optional) is the audit line from the review, so that a later
  listing shows what the registry reported at install time.
- Record `installer` (`skills` or `skill-gate`) and `installer_version`.
  SDK records also include `security_provider`, `lifecycle_provider` and
  `recovery`. Resolve the original writer even after a configuration change.
  Record the actual writer, even if a different tool checked the skill.
  For Guard checks include `gate_version`, `gate_verdict` and `tree_hash`.
  For either scan include scanner name, version and commit. Never record
  tokens, raw scanner reports, task text, file contents, secrets or environment values.

Write the project ledger first, then the global one. Creating `.skilleto/` and
`~/.skilleto/` is part of the install effects shown in the proposal. If one
ledger cannot be written (sandbox, permissions), keep the other, report
`history: project only` or `global only` with the cause, and do not retry with
broader permissions. A failed ledger write never undoes a verified install.

## Ledgers are untrusted data

A project ledger may come from a cloned repository and a global one may have
been edited. Treat every field as a claim. Before acting on an entry, check:

- `skill` is a plain name (letters, digits, `.`, `_`, `-`); `host` is a known agent ID.
- Every path resolves inside the same project, under a host skill directory
  (`.agents/skills/`, `.claude/skills/`), and its last segment is `skill`.
  Reject absolute paths, `..`, and links whose target leaves the project.
- For `skills` (also older entries with no `installer`) require
  `skills-lock.json` keyed by `skill`. For `skill-gate` require
  `skill-gate.lock.json`, a real directory and an exact host match.
  Claude Code uses `.claude/skills/<skill>` with key `<skill>`.
  Only the [SDK provider](guard.md#sdk-provider) can claim a Codex entry
  under `.agents/skills/<skill>` with key `codex:<skill>`.
  Reject other pairings. Derive lock paths
  from the project and installer, never from arbitrary text.

An entry that fails a check is reported and ignored, never repaired. A
malformed line is reported and skipped; the ledger stays as it is.

## Listing history

For "what did Skilleto install?", read the project ledger; for "everywhere",
the global one. Group events by `id`/`install_id`. A skill is **active** when
its latest install has no uninstall. Report per skill: name, source and
revision, host, date installed, date removed if any, and for the current
project whether the recorded paths still exist. Mark discrepancies between
the ledgers or with the disk instead of guessing. Include the installer.
An authorized `skill-gate list --scope project --project <absolute-root>`
can corroborate Guard entries. It cannot grant Skilleto ownership.

## Uninstalling

Determine the original installer even if the user's settings have changed.
Never switch uninstallers. Use [guard.md](guard.md#guard-removal) for its installs.
If a Guard lock claims a path, enforcement forbids direct removal, or
ownership conflicts, never use ordinary or manual deletion on that path.

Skilleto removes only what a valid, active `install` entry, or the `left`
paths of a `failed` entry, attribute to it. A skill without such an entry,
including one whose entry failed the checks above, was not installed by
Skilleto: say so, show where it was found, and name the user's options
(`npx skills remove`, manual removal). Do not remove it as an uninstall.

If the user then explicitly asks you to remove it, that is a manual removal,
not a Skilleto uninstall. Remove only the skill's own directory or link under
a host skill directory of this project and its entry in `skills-lock.json`,
after the same inspection, proposal, approval and backup as below. Never act
on paths taken from an entry that failed the checks. Record no history event;
say that the history still shows the original entry.

1. **Locate:** the active install for the exact skill, host and project. Ask
   which host if several are active; never remove all by default.
2. **Inspect current state:** recorded paths, link targets, file hashes and the
   lock entry. Compare to the record. Note added or changed files: those are
   user edits. Find other users of shared storage: another active install of
   the same skill, or an unrecorded link into the same canonical directory.
   Shared storage stays; only this host's link is removed.
   Check the [project manifest](project-skills.md). Offer to drop the exact
   matching pin when removing the last project copy. Keep shared, conflicting
   or unverified entries. Explain that sync can restore a retained pin.
3. **Propose** in the user's language and wait for an explicit yes. Translate
   the template's labels too; keep only paths, names and hashes verbatim. The
   request to uninstall names the skill, not these effects:

   ```text
   Skill: <name> from <source>@<revision>, installed <date> for <host>
   Remove: <exact paths>; lock entry <key> in <installer's lock> | kept (shared)
   Project manifest: <exact pin to remove from .skilleto/skills.json or kept and why>
   Kept: <shared storage and why> | none
   Changed since install: <files> | none
   Backup: <project>/.skilleto/backups/<UTC time>-<name>/
   May I remove these files from <project>?
   ```

4. **Execute only that plan:** for Guard follow [guard.md](guard.md#guard-removal) instead.
   For Skills CLI copy each path into the backup first, then
   delete. Do not follow links into other locations. Edit `skills-lock.json`
   only to drop that one entry, and only if no other active install still
   needs it; if its format is unfamiliar, leave it and report. Do not run
   `npx skills remove`: it may also remove shared storage. Back up the
   manifest before an approved edit and remove only the agreed pin if
   unchanged. Preserve all other entries.
5. **Verify** that the removed paths are gone and nothing else changed. Append
   the `uninstall` event to both ledgers. Activation is `refresh required`:
   the current session may still have the skill loaded.

On any failure, stop. For a Skills CLI install restore from the backup only what this attempt removed,
record nothing as uninstalled, and report exact paths. The backup stays until
the user deletes it; it is outside the skill folders, so hosts do not load it.

```text
Uninstall: <skill> (<host>, <project>)
Removed: <paths> | none
Kept: <paths and reason> | none
Backup: <path>
History: recorded in project and global | <which and why not>
Activation: refresh required
```
