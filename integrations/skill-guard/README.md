# Guard provider for the Skilleto SDK

Start with the [PR handoff for the Guard maintainer](PR-HANDOFF.md) and
[technical review](REVIEW.md). The draft includes fixes from both rounds.

This is a development patch for [MilJav11/skilleto-guard](https://github.com/MilJav11/skilleto-guard/tree/f023d29c3e99b98a6b81cce7b17d143efa913caa)
in response to [Skilleto issue 2](https://github.com/sgtkingo/Skilleto/issues/2).
It targets commit `f023d29c3e99b98a6b81cce7b17d143efa913caa`. The proposed
provider is unreleased. The regular `--with-guard` switch remains on the
published Guard 0.1.3. Never apply this patch to an installed runtime.

## Reproduce the checkout

Review [guard-sdk.patch](guard-sdk.patch) and the pinned upstream code before use.
The diff includes the provider, engine and CLI changes, Windows compatibility
and tests. The upstream MIT license and notices remain in its checkout.
Start in the Skilleto repository with a fresh destination. The commands below
use PowerShell, Git and Python 3.12. Stop on any error.

```powershell
$patch = (Resolve-Path -LiteralPath integrations/skill-guard/guard-sdk.patch).Path
$base = 'f023d29c3e99b98a6b81cce7b17d143efa913caa'
$guard = Join-Path $PWD '.test-lab/guard-review'
git -c core.autocrlf=false clone --no-checkout https://github.com/MilJav11/skilleto-guard.git $guard
git -C $guard -c core.autocrlf=false checkout -b feat/skilleto-sdk $base
git -C $guard -c core.autocrlf=false apply --check $patch
git -C $guard -c core.autocrlf=false apply $patch
git -C $guard status --short
```

Keep the checkout and the SDK outside the target project for actual use.
The examples use a lab directory only for tests in disposable projects.

## Run tests

The tests run only when `SKILLETO_GUARD_SOURCE` points to an explicitly trusted
checkout. This opts in to importing Python from that checkout. By default
the test suite uses the upstream scanner fixtures. The isolated launcher is
also exercised as a subprocess for listing and removal.

```powershell
$env:SKILLETO_GUARD_SOURCE = $guard
python tests/test_guard_integration.py -v
Push-Location -LiteralPath $guard
try {
    python -m unittest tests.test_project_hosts tests.test_cli.CliTest tests.test_cli.RealIoTest tests.test_cli.LauncherTest tests.test_gate.CheckTest tests.test_gate.InstallTest tests.test_gate.NameCollisionTest tests.test_gate.UninstallAuditTest tests.test_gate.RepoPathGateTest tests.test_scanner_pin tests.test_state tests.test_radar_discover.InstalledAndSelectTest tests.test_repo_layout tests.test_scanners.ParseTest tests.test_claude_hook.ProtectedPathBashTest tests.test_claude_hook.FileToolTest
} finally {
    Pop-Location
}
```

For the real scanner run, verify the NVIDIA origin, detached commit
`9af01233e8f77a83c230829787e243e56d5c24e7` and frozen virtual environment as
described in [security setup](../../docs/SECURITY-TOOLS.md). Put its `Scripts`
or `bin` first on PATH in a dedicated test shell. Confirm `skillspector --version`
prints `SkillSpector v2.13.9`. In the same shell run

```powershell
$env:SKILLETO_REAL_SCANNER = '1'
python -m unittest discover -s tests -p 'test_*.py' -v
```

The tests inject local GitHub archives and registry replies, invoke Guard's
actual parser, verdict engine, locks and filesystem operations, and optionally
run the real scanner. They exercise both project targets without opening agent
sessions or enabling hooks. No candidate code runs. See [results](../../tests/results.md).

## Embed the provider

Install the [SDK](../../sdk/README.md) in the trusted host environment and make
the reviewed Guard source package available there. Register the provider in
host code before reading policy. The `run_guard` callback accepts a list of
arguments without the program name and returns a pair of exit code and JSON
stdout. Bind it to the approved CLI, preserve the agent's prompts and hooks,
keep stderr separate and never log token arguments. Use a private, absolute
Guard cache outside the project. The CLI must resolve that same directory.

```python
from skilleto_sdk import Core, SkillsSh
from skill_gate.skilleto_plugin import SkillGuard


def make_core(user_config_dir, guard_cache, run_guard, fetch_audit):
    guard = SkillGuard(invoke=run_guard, cache=guard_cache)
    return Core(user_config_dir, providers=[guard, SkillsSh(fetch=fetch_audit)])
```

Skilleto's `--with-guard` selects `skill_guard` automatically with the
published CLI. For a separately configured development host, select the
provider in the user's `config.json` after registering the matching adapter.
A separate `registries.json` is optional. Its default uses `skills_sh`.

```json
{"v":2,"security":{"provider":"skill_guard"},"lifecycle":{"provider":"auto","recovery":"backup"}}
```

The example registers Guard and audit access only. Supply a native writer
if the same host also supports passive installations. Keep Guard registered
for removing its earlier installs even if the current security preference
changes. The optional module is imported only by SDK hosts. The upstream
CLI, including its legacy Claude workflow, has no dependency on Skilleto.

## What changes upstream

| Operation | Behavior |
| --- | --- |
| Check | The provider validates source, full SHA, directory, name, quarantine hash, proof, verdict, findings and pinned scanner. Guard always rechecks before writing. |
| Install | Explicit `--host`, `--expected-verdict` and `--expected-findings` require a fresh project copy, a complete scan and no overrides. The SDK supplies a matching `--install-id`. |
| Project lock | For a skill named `test`, v2 uses `codex:test` and `claude-code:test`. An identical managed peer may coexist. `.skill-gate.write.lock` coordinates writers across caches. |
| Uninstall | The caller supplies the approved current tree, lock entry digest, archive ID and recovery mode. Guard compares them under its lock, preserves edits and removes only the selected entry. Legacy removal cannot delete managed entries. |
| Recovery | Use [SDK recovery](../../sdk/README.md#guard-operation-recovery) for interrupted commits, partial histories or a verified missing directory. Report committed ledger and pin warnings. |
| Windows | The prototype uses a platform file lock, verifies virtual environment metadata and captures scanner JSON stdout on Windows. The existing hook adapter remains Claude-specific. |

**Guard lock v1 is deprecated.** Guard reads v1 and early v2 bare Claude
keys. Only a successful lock write persists migration. Ambiguous aliases
block the operation. Empty locks stay at v2. Upgrade all writers before
migration because v1-only clients refuse the whole v2 lock.

Both recovery modes move the current tree to a unique project archive.
`backup` first verifies an independent temporary copy. `atomic` uses a
same-filesystem rename directly. A lock-save failure attempts to put the
directory back. Only the rename is atomic. Keep the workspace quiet. An
interruption, external mutation, ledger failure or history failure can require
manual reconciliation of the archive and records. Fresh installation from the
retained pin requires another review and approval. User edits stay in the archive.
