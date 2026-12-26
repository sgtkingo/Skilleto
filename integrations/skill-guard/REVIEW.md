# Technical review of the Guard SDK integration

Two review rounds identified issues in the provider and its SDK consumer.
The fixes below are ready for maintainer review. Neither reviewer has
approved the final commits. This document records the verification done
after their feedback.

| Revision | Reference |
| --- | --- |
| Upstream Guard base | `f023d29c3e99b98a6b81cce7b17d143efa913caa` |
| First development snapshots | Guard `6060dc3` and Skilleto `f61d3be` |
| Guard after review fixes | `8a80f0f99fb37a8b31523f55c09be43558abf3db` |
| Guard with symmetric v2 keys | `2888aac4298c3728e0867aa09ef11b08fbf7ce8f` |
| SHA-256 of [guard-sdk.patch](guard-sdk.patch) | `6db3d0140307fe6b57fa04c09964255956ae3d79b07acab6b6a1313f0af5859e` |

## First round

Claude Code reviewed the initial diff and selected sources as text. It
requested changes. Follow-up checks used disposable project directories.

| Concern | Revised behavior |
| --- | --- |
| Changing provider version or scanner pin invalidated earlier installs | Lookup and removal compare the original installer, scanner evidence, verdict and install ID. A narrow compatibility path handles v1 preview receipts. |
| Approved redirected user directories were rejected | Canonicalize trusted roots. Reject redirected descendants and linked state files. Pass the physical cache path to the scanner. |
| A ledger failure could mask a committed change | Record warnings, handle empty ledgers and verify the operation ID even when peers append. Never reinstall to repair metadata. |
| Earlier clients could remove a managed Claude copy directly | A v2 lock makes older clients reject the entire project. Empty locks stay at v2. |
| A missing directory could block reinstall indefinitely | Require both histories, the original entry, an absent target and separate consent to forget metadata. Moved projects still require inspection. |

## Second round

Claude confirmed progress on all five items in its static review and asked
for SDK recovery changes before merge. It also requested checks for adoption,
historical receipts, scanner selection and interrupted writes. Codex reviewed
the implementation independently and reproduced failures with local fixtures.
It also requested changes. The final fixes address the following cases.

| Failure | Fix and regression coverage |
| --- | --- |
| An active write could be reconciled twice | An OS lock excludes concurrent recovery. Pending event ownership is checked before replacement and removal. Replaying a verified event only fills missing history lines. |
| An interruption could strand an intent | Classify uncommitted operations, verified commits, edits after commit and an archive with a surviving lock. Ask before closing or repairing records. |
| Rollback could delete edits or undo a completed rename after lock replacement | Inspect lock state before rollback. Preserve promoted content in a recovery directory. Test an interrupt immediately after the lock save on both paths. |
| Two caches could overwrite one project lock | Serialize project writers separately from cache activity. Verify the sibling and project lock again before promotion. |
| An older adapter could commit an unrelated ID | Check protocol and capabilities before approval. Keep the current adapter for reading preview receipts. |
| New findings could reuse the same REVIEW approval | Bind all finding fields to a digest and compare on recheck. Keep an independent copy of the removal approval evidence. |
| Missing trailing LF or failed pin writes could obscure the outcome | Preserve the JSONL line boundary, store pin intent and surface `pin_unverified`. |
| Adoption and scanner selection needed confirmation | Tests cover adoption of both hosts. The scanner runner uses the identified executable for both version and scan calls. |

## Follow-up on lock compatibility

Guard lock v1 is deprecated. After the review rounds, both host keys became
explicit. The example uses `claude-code:test` and `codex:test`. Tests cover
legacy v1 and early v2 records, unchanged history, conflicting aliases and
the first write after a read-only lookup. Migration never grants ownership
to the SDK. No further reviewer sign-off is implied.

## Verification and release limits

The [reproduction guide](README.md) runs against a clean checkout. Applying
the exported patch reproduced the exact Git tree of the revised Guard commit.
Windows tests exercised the actual parser and filesystem, local archive and
registry fixtures, the real pinned scanner and an isolated launcher for
listing and removal. The SDK wheel also imported in isolated Python.
See [test results](../../tests/results.md) for counts and limitations.

A separate compatibility probe loaded the original Guard implementation
against a managed Claude copy. Both installation and removal refused v2
before backup or deletion. The lock bytes and edited file were unchanged.
This Windows probe substituted the unavailable POSIX locking primitives.

A broader review-time Windows sample of 227 Guard tests had 12 failures,
five errors and six skips. The same 17 failures and errors occurred on the
pre-fix development snapshot. The affected tests assume POSIX paths, shell
quoting, executable permissions or Windows symlink privileges. The focused
checks do not establish full Windows support.

Before release, review the lock migration with the maintainer, verify the
full upstream POSIX suite, and exercise actual agent sessions and permission
prompts. The new CI job checks the SDK and patched Guard on Linux and
Windows with local scanner fixtures. It does not install agents or hooks.
Power loss across separate filesystem writes and relocated checkouts can
still require manual inspection. See the [maintainer handoff](PR-HANDOFF.md).
