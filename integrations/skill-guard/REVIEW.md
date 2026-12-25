# Technical review of the Guard SDK patch

**Disposition · Request changes before merge**
Reviewed on 2026-12-25 against Guard `f023d29c3e99b98a6b81cce7b17d143efa913caa`.
The SHA-256 of [guard-sdk.patch](guard-sdk.patch) is
`3571a1e24e786f8aa5250d0ca38dfad16ac74b5ee844e3e8b426856010b93733`.

Claude Code 2.1.358 reviewed the diff, selected Guard sources, SDK contracts, configuration, core, state and cross-repository tests as text with tools disabled. The follow-up checks below were run separately in disposable Windows projects using Python 3.12.12. The reviewed implementation remains unchanged. See the [maintainer handoff](PR-HANDOFF.md) for scope and proposed sequencing.

## Findings checked against the implementation

### 1. High · Existing installs after an upgrade

**Reproduced independently for both changes.** Install a clean Codex fixture. Change only the provider version and call `Core.lookup`. The SDK reports an install record mismatch. Repeat from a fresh install and change only the expected scanner version. Guard rejects the historical scanner evidence. Neither case changes the files.

- SDK `state.require_active` builds the expected event using the current writer version.
- Guard `SkillGuard.verify` invokes `_identity` with the current scanner constant.

Keep the historical version and scanner evidence in the receipt. Define compatible reader versions and verify the original evidence against both histories and the Guard lock. Keep current scanner requirements for fresh checks. Test a valid upgrade and a tampered receipt separately.

### 2. High · Trusted roots and redirects

**Reproduced at the path-check level.** Pass a temporary data directory reached through a Windows junction to `gate._no_links`. The base function accepts the state paths. The patched function refuses them. The original module's POSIX-only `fcntl` import was stubbed for this comparison. A complete legacy POSIX run remains outstanding.

Resolve approved roots consistently and retain descendant, hard-link and state-file checks. Confirm the intended policy for linked home and data directories with the maintainer. A stricter policy would need migration guidance.

### 3. High · An error can follow a committed change

**Reproduced.** Inject an `OSError` at `skill_gate.gate.append_ledger` after `save_lock`. Inspect the target, project lock, archive and both SDK histories before retrying.

| Operation | Files and Guard lock | SDK outcome |
| --- | --- | --- |
| Install | Target present, `codex:clean` recorded | Only a failed event. Lookup finds no active install. |
| Remove | Target absent, key gone, archive preserved | Earlier install remains active plus a failed event. Lookup cannot verify the lock. |

A second reproduction starts with a zero-byte `skills-ledger.md`. `append_ledger` writes the header only for an absent file. `SkillGuard._verify_append` expects the header for both empty and absent files. Verification fails after the install is already on disk.

Define a result for a committed change with incomplete bookkeeping, including operation ID and recovery evidence. Keep it distinguishable from a clean success or a refusal before writing. Validate the specific operation and expose an explicit reconciliation path. Test cleanup failure and unrelated concurrent ledger appends too. Those two additional cases come from static review.

### 4. Medium · Orphaned entries

**Reproduced for a missing target.** Move an installed fixture out of the expected directory. `Core.uninstall` raises `FileNotFoundError` while taking the snapshot. History remains active. A relocated checkout is a related static concern because the lock stores absolute paths. Add an approved metadata-only reconciliation operation that never follows an old path to delete data.

### 5. Medium · Older writers can remove a managed Claude copy

**Confirmed with a mocked deletion.** Install a Claude fixture using the patch. Pass that project lock to the base revision's uninstall function. The original function reaches `shutil.rmtree` on the managed Claude directory. The test intercepted that call before deletion. It stubbed the POSIX import and exercised the function without its platform lock. A full run of the older CLI on its supported OS is still needed.

A bare Claude key plus lock version 1 allows the old reader to accept the entry. The patched CLI's own legacy-mode refusal cannot protect against an old binary. Prefer a lock format old writers reject. Test both replacement and removal across versions.

## Other review comments

- **Python version.** Claude flagged `Path.is_junction` conditionally. Guard already requires Python 3.12 or newer in its [upstream README](https://github.com/MilJav11/skilleto-guard/blob/f023d29c3e99b98a6b81cce7b17d143efa913caa/README.md). The standalone SDK has a separate Python 3.11 minimum. No Guard version regression here.
- **Peer matching.** Refusing a legacy or modified peer is intentional. Improve the message to identify whether metadata, source or content differs.
- **CLI compatibility.** The new uninstall parser disables abbreviated flags. Document full option names such as `--project` in migration notes.
- **Packaging and other consumers.** Upstream `install.sh` enumerates `skill_gate/*.py`. Verify an installed runtime, audit, radar and adoption separately before release.
- **Platform coverage.** The real Windows scanner ran in the integration suite. Add direct tests for scanner timeout, an existing report path, and two processes competing for the Windows lock. Run the same pinned integration suite on POSIX and exercise actual host prompts.

## Positive controls

All six focused Guard tests passed again without the SDK on the import path. A separate two-host check preserved an edited Codex file in the archive and left the Claude directory and lock entry intact. The [full run record](../../tests/results.md) describes the earlier suite and its limits.
