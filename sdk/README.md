# Skilleto SDK

An optional Python library for embedding Skilleto in a trusted host. The portable
Markdown skill has no dependency on this package. SDK 0.1.0 uses provider API
v1, user configuration v2 and registry, project manifest and history formats v1.

Use Python 3.11+ for the SDK and 3.12+ with the [Guard prototype](../integrations/skill-guard/README.md).
From a reviewed Skilleto checkout, install into a dedicated environment with
`python -m pip install ./sdk`. There are no runtime dependencies. The repository
tests can import the source directly without installing it.

## Trust boundary

The host supplies trusted provider **instances**, an absolute user data directory
(usually `~/.skilleto` or `$SKILLETO_HOME`) and a verified absolute project root.
Providers are Python code with the host's permissions. Register only reviewed
implementations. Configuration selects IDs among those instances. No automatic
entry point loading, code from a candidate, shell command or download comes from
the JSON files. The host owns network and tool permission prompts, including
scanner execution, before calling the SDK. It also owns host session refresh
and hook enforcement.

The [user configuration](../README.md#optional-security-tools) selects
`passive_local` by default. The native writer and discovery transport come
from the embedding host. A missing required implementation raises `Refused`.
Selecting `skill_guard` requires its check and its writer. Both modes honor
the registry switch. An unknown configuration version, ambiguous key,
unavailable provider or unsupported recovery mode stops the operation.

## Provider contracts

Every provider declares a stable `id` and integer `api_version = 1`. Register
each ID once. One object can implement multiple roles. See [contracts.py](skilleto_sdk/contracts.py).

| Role | Methods | Responsibility |
| --- | --- | --- |
| `RegistryProvider` | `search(query)` | Produce pinned `Candidate` objects in source priority order |
| `AuditProvider` | `audit(candidate)` | Return registry evidence, separate from source review |
| `ScannerProvider` | `scan(request)` | Inspect a staged artifact and return `Evidence` |
| `SecurityProvider` | `check(request)` | Bind the decision to the candidate and optional proof for the writer |
| `LifecycleProvider` | `lock`, `install`, `verify`, `uninstall` | Own the installation, lock and recovery copy. Declare `version` and optionally `installer` and `recoveries` |
| `HostAdapter` | immutable `id` and `directory` | Select a project destination. `CODEX` maps to `.agents`, `CLAUDE` to `.claude` |

The lifecycle `lock(request)` returns the project lock filename and key.
`verify(receipt)` must check ownership against independent installer state,
raise on a mismatch and return a comparable snapshot. `install(proposal)`
must refuse replacement and recheck any proof just before writing.
`uninstall(removal)` must compare the approved current hash, retain the exact
directory at `removal.backup` and remove only its own entry. An omitted
`recoveries` declaration allows `backup` only. The first SDK version supports
plain project directories with regular files and a `SKILL.md`. Shared links,
updates, global installs, automatic adoption and arbitrary backup restoration
are outside this contract.

`SkillsSh(fetch=..., search=...)` implements `skills_sh`. The host returns
raw skills.sh audit JSON text from `fetch(url)`, or `None` for a missing
audit or timeout. The SDK checks candidate identity, status and risk across
providers. A missing audit is disclosed and leaves the independent review
in force. The optional search callback returns pinned candidates. Other
registry types need their own adapter. `Core.discover` respects priority,
discovery and enabled flags. It performs no automatic installation.

`SkillSpector(staged=..., invoke=...)` implements standalone passive scans.
The host supplies a private staging directory for the reviewed request and
binds `invoke(argv)` to the verified NVIDIA SkillSpector 2.13.9 executable
from commit `9af01233e8f77a83c230829787e243e56d5c24e7`. Verify its origin
before execution. The adapter checks version, result, scope, findings and
the staged hash before and after the scan. Use a clean working directory
outside the skill. Guard supplies its own scanner evidence when selected.

## Host use

The following function takes host callbacks and a previously reviewed pin.
The host presents the project, host, source, full revision, changes, audits
and findings to the user. It returns literal `True` from the approval callback
only for the approved operation. Do not log evidence tokens.

```python
from skilleto_sdk import CODEX, Candidate, Core, Request, SkillsSh


def install_reviewed(home, project, guard, fetch, pin, review, approve):
    core = Core(home, providers=[SkillsSh(fetch=fetch), guard])
    request = Request(project, CODEX, Candidate(**pin))
    return core.install(request, review=review, approve=approve, record_pin=True)


def remove_reviewed(home, guard, request, approve):
    core = Core(home, providers=[guard])
    receipt = core.lookup(request)
    return core.uninstall(receipt, approve=approve)
```

`pin` contains `source` as `owner/repo`, a full lowercase Git `revision`,
a repository-relative `path` and a single `name`. `review` is the host's
independent `Verdict`. A confirmed problem is `BLOCK`. Any remaining `REVIEW`
requires verified mitigations (`mitigated=True`) and informed approval.
`audit_fail=review` can turn only a registry block into a review. All other
blocks stand. A disabled registry or scanner never grants approval.

An install writes the optional project pin only when requested. The SDK
verifies the file tree and installer state and records the actual writer
in project and user histories. On restart use `lookup(request)` to reconcile
both histories with the original lock. Removal uses that writer and recovery
mode even after a policy change. Removing a local copy preserves the project
pin. A new approved install from it can restore the reviewed revision. Keep
the archive for user edits. Treat partial failures as a request to inspect
disk, lock and both histories. Never retry through another provider.

## Guard operation recovery

The Guard adapter must support project protocol 2. New writes bind the full
findings digest, review verdict and install ID. **Guard lock v1 is deprecated.**
Guard reads v1 and early v2 keys without modifying the file, then writes
`claude-code:<name>` and `codex:<name>` on the next lock update. Older
clients cannot read v2. An empty lock stays at v2. The current adapter
recognizes matching `0.1.3+skilleto.1` and `0.1.3+skilleto.2` receipts,
including the original Claude key in their immutable histories.

Guard serializes project writes across caches with `.skill-gate.write.lock`.
The SDK journals each approved operation in `<home>/pending/` and keeps
an adjacent OS lock while it runs. Leave the lock file in place. A live
operation excludes reconciliation. If a call is interrupted, display the
plan returned to `approve` by `core.reconcile(request, approve=approve)`.

| Resolution | Effect after approval |
| --- | --- |
| `abandon_uncommitted` | Clear the verified, uncommitted intent. |
| `complete_history` | Append only missing events, preserving original evidence and reporting later edits. |
| `archive_only` | Record a failed removal with the verified backup path. The original lock remains active. |

For a verified stale entry with a missing target, obtain separate consent
for `core.forget_missing(receipt, approve=approve)`. It closes the lock and
both histories without touching the archive or pin. Recovery never replays
file changes. Conflicting histories, changed archives and moved checkouts
require manual inspection.

Read `core.last_warnings` after each operation. A committed installation can
have an unverified pin (`pin_unverified`) or a missing or unverified Guard
ledger append (`ledger_write_failed` or `ledger_unverified`). Surface these
outcomes and inspect the records before another change. No automatic
manifest repair or replay of the Guard ledger takes place.

## Tests

From the repository root run `python tests/test_sdk.py -v`. The
[Guard integration suite](../tests/test_guard_integration.py) also exercises
real CLI parsing, both project targets and the optional real scanner. Its
[setup guide](../integrations/skill-guard/README.md) includes the exact base
revision and instructions to replay the patch.
