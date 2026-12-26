"""Use disposable homes and simulated third-party processes. No package or network access."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "tools/install_security.py"
spec = importlib.util.spec_from_file_location("install_security", HELPER)
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


@unittest.skipUnless(shutil.which("git"), "needs git")
class CheckoutTests(unittest.TestCase):
    def test_detached_local_git_pin(self):
        # Substitute a local origin. Run all Git commands with the real executable.
        with tempfile.TemporaryDirectory() as temp:
            origin, destination = Path(temp) / "origin", Path(temp) / "checkout"
            origin.mkdir()
            destination.mkdir()
            run = setup.run
            run("git", "init", "--quiet", "--template=", cwd=origin)
            (origin / "example").write_bytes(b"fixture")
            run("git", "add", "example", cwd=origin)
            run("git", "-c", "user.name=Test", "-c", "user.email=t@example.invalid",
                "commit", "--quiet", "-m", "fixture", cwd=origin)
            sha = run("git", "rev-parse", "HEAD", cwd=origin)

            def local(*args, cwd):
                if args[:3] == ("git", "remote", "add"):
                    args = (*args[:-1], origin.as_uri())
                return run(*args, cwd=cwd)

            with mock.patch.object(setup, "run", local):
                setup.checkout(("example/fixture", sha), destination)
            self.assertEqual((destination / ".git/HEAD").read_text().strip(), sha)
            self.assertEqual((destination / "example").read_bytes(), b"fixture")


@unittest.skipUnless(sys.version_info >= (3, 12), "security setup needs Python 3.12+")
class SecuritySetupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="security setup ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.bin = self.home / ".local/bin"
        self.runtime = self.home / ".local/share/skill-gate"
        self.scanner = self.home / ".local/share/skilleto" / f"skillspector-{setup.VERSION}"
        self.calls = []
        self.commits = {}
        self.version = f"SkillSpector v{setup.VERSION}"
        for patch in (
            mock.patch.dict(os.environ, {"XDG_DATA_HOME": "", "SKILLETO_HOME": ""}),
            mock.patch.object(setup.shutil, "which", return_value="/tools/fake"),
            mock.patch.object(setup, "run", side_effect=self.fake_run),
            mock.patch("builtins.print"),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def fake_run(self, *args, cwd):
        self.calls.append(args)
        if args[:2] == ("git", "fetch"):
            self.commits[cwd] = args[-1]
        if args[:2] == ("git", "rev-parse"):
            return self.commits[cwd]
        if args[:2] == ("git", "checkout") and args[-1] == setup.GUARD[1]:
            for name in ("bin/skill-gate", "skill_gate/cli.py", "policy/default.json", "LICENSE",
                         "tests/private.txt", "install.sh"):
                path = cwd / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(b"fixture")
        if args[:2] == ("uv", "sync"):
            launcher = cwd / (".venv/bin/skillspector" if setup.POSIX else ".venv/Scripts/skillspector.exe")
            launcher.parent.mkdir(parents=True)
            launcher.write_bytes(b"scanner")
        if args[-1] == "--version":
            return self.version
        return ""

    def test_pins_match_entrypoints_and_instructions(self):
        digest = hashlib.sha256(HELPER.read_bytes()).hexdigest()
        for entry in ("install.sh", "install.ps1"):
            self.assertIn(digest, (ROOT / entry).read_text(encoding="utf-8"))
        instructions = (ROOT / "skills/skilleto/references/security-tools.md").read_text(encoding="utf-8")
        self.assertIn(setup.GUARD[1], instructions)
        self.assertIn(setup.SCANNER[1], instructions)
        self.assertIn(setup.VERSION, instructions)

    def test_check_has_no_side_effects(self):
        setup.install(self.home, guard=setup.POSIX, check=True)
        self.assertEqual(self.calls, [])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_standalone(self):
        setup.install(self.home, guard=False, check=False)
        self.assertEqual(list(self.commits.values()), [setup.SCANNER[1]])
        sync = next(args for args in self.calls if args[0] == "uv")
        self.assertTrue({"--frozen", "--no-dev", "--no-python-downloads", "--no-config"} <= set(sync))
        self.assertFalse(self.runtime.exists())
        self.assertFalse((self.home / ".skilleto/config.json").exists())
        self.calls.clear()
        setup.install(self.home, guard=False, check=True)
        self.assertEqual(self.calls, [])

    def test_guard_layout_and_pins(self):
        # Simulate just publication of the two POSIX symlinks on Windows.
        with mock.patch.object(setup, "POSIX", True), mock.patch.object(Path, "symlink_to", autospec=True) as link:
            setup.install(self.home, guard=True, check=False)
        self.assertEqual(list(self.commits.values()), [setup.GUARD[1], setup.SCANNER[1]])
        link.assert_any_call(self.bin / "skillspector", self.scanner / ".venv/bin/skillspector")
        link.assert_any_call(self.bin / "skill-gate", self.runtime / "bin/skill-gate")
        manifest = (self.runtime / ".skill-gate-sha256").read_text().splitlines()
        files = {line[66:] for line in manifest}
        self.assertEqual(files, {"bin/skill-gate", "skill_gate/cli.py", "LICENSE", "policy/default.json"})
        self.assertFalse((self.runtime / "tests").exists())
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.home / ".agents").exists())
        config = self.home / ".skilleto/config.json"
        self.assertEqual(json.loads(config.read_bytes()), {"v": 2, "security": {"provider": "skill_guard"}})

    def test_existing_settings_and_custom_home(self):
        root = self.home / "custom"
        root.mkdir()
        path = root / "config.json"
        cfg = {"v": 2, "security": {"provider": "passive_local", "audit_fail": "review",
                                     "checks": {"registry_audits": False, "skillspector": True}},
               "lifecycle": {"provider": "native", "recovery": "atomic"}}
        path.write_text(json.dumps(cfg))
        (root / "registries.json").write_bytes(b"untouched")
        with mock.patch.dict(os.environ, {"SKILLETO_HOME": str(root)}), mock.patch.object(setup, "POSIX", True):
            setup.install(self.home, guard=True, check=True)
            self.assertEqual(json.loads(path.read_bytes()), cfg)
            with mock.patch.object(Path, "symlink_to", autospec=True):
                setup.install(self.home, guard=True, check=False)
        cfg["security"]["provider"] = "skill_guard"
        cfg["lifecycle"]["provider"] = "auto"
        self.assertEqual(json.loads(path.read_bytes()), cfg)
        self.assertEqual((root / "registries.json").read_bytes(), b"untouched")
        self.assertFalse((self.home / ".skilleto").exists())

    def test_legacy_config_and_idempotent_activation(self):
        updated = setup.guard_config(b'{"v":1,"skillspector":true,"audit_fail":"review"}')
        self.assertEqual(json.loads(updated), {"v": 2, "security": {"provider": "skill_guard",
                         "checks": {"skillspector": True}, "audit_fail": "review"}})
        self.assertEqual(setup.guard_config(updated), updated)

    def test_invalid_config_fails_before_download(self):
        path = self.home / ".skilleto/config.json"
        path.parent.mkdir()
        for raw in (b'{', b'{"v":2,"v":1}', b'{"v":3}', b'{"v":2,"security":{"checks":{"skillspector":1}}}'):
            path.write_bytes(raw)
            with mock.patch.object(setup, "POSIX", True), self.assertRaises(ValueError):
                setup.install(self.home, guard=True, check=False)
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(self.calls, [])

    def test_concurrent_edit_is_preserved(self):
        path = self.home / "config.json"
        path.write_bytes(b'{"v":2}')
        with self.assertRaisesRegex(ValueError, "changed"):
            setup.activate_guard(path, None, setup.guard_config(None))
        self.assertEqual(path.read_bytes(), b'{"v":2}')

    def test_config_error_rolls_back_tools(self):
        path = self.home / ".skilleto/config.json"
        path.parent.mkdir()
        path.write_bytes(b'{"v":2}')
        with mock.patch.object(setup, "POSIX", True), mock.patch.object(Path, "symlink_to", autospec=True), \
                mock.patch.object(setup.os, "replace", side_effect=OSError("disk")), self.assertRaises(OSError):
            setup.install(self.home, guard=True, check=False)
        self.assertEqual(path.read_bytes(), b'{"v":2}')
        self.assertEqual(list(path.parent.iterdir()), [path])
        self.assertFalse(self.runtime.exists())
        self.assertFalse(self.scanner.exists())

    def test_native_windows_guard_stops_before_writes(self):
        with mock.patch.object(setup, "POSIX", False), self.assertRaisesRegex(ValueError, "WSL"):
            setup.install(self.home, guard=True, check=False)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(self.calls, [])

    def test_existing_file_stops_both_installs(self):
        self.bin.mkdir(parents=True)
        existing = self.bin / "skill-gate"
        existing.write_bytes(b"keep")
        with mock.patch.object(setup, "POSIX", True), self.assertRaisesRegex(ValueError, "exists"):
            setup.install(self.home, guard=True, check=False)
        self.assertEqual(existing.read_bytes(), b"keep")
        self.assertEqual(self.calls, [])

    def test_rejects_redirected_runtime(self):
        with mock.patch.object(setup, "POSIX", True), mock.patch.dict(
                os.environ, {"XDG_DATA_HOME": str(self.home.parent)}), self.assertRaisesRegex(ValueError, "unsafe"):
            setup.install(self.home, guard=True, check=False)
        self.assertEqual(self.calls, [])

    def test_wrong_commit_cannot_reach_checkout(self):
        setup.run.side_effect = lambda *args, cwd: self.calls.append(args) or "0" * 40
        with self.assertRaisesRegex(ValueError, "unexpected commit"):
            setup.install(self.home, guard=False, check=False)
        self.assertFalse(any(args[:2] == ("git", "checkout") for args in self.calls))
        self.assertFalse(self.scanner.exists())

    def test_scan_setup_failure_cleans_both_new_tools_only(self):
        self.version = "SkillSpector v0.0.0"
        keep = self.home / "keep"
        keep.write_bytes(b"keep")
        with mock.patch.object(setup, "POSIX", True), self.assertRaisesRegex(ValueError, "version"):
            setup.install(self.home, guard=True, check=False)
        self.assertFalse(self.scanner.exists())
        self.assertFalse(self.runtime.exists())
        self.assertFalse(self.bin.exists())
        self.assertFalse((self.home / ".skilleto/config.json").exists())
        self.assertEqual(keep.read_bytes(), b"keep")

    def test_missing_dependency_stops_before_writes(self):
        setup.shutil.which.return_value = None
        with self.assertRaisesRegex(ValueError, "required"):
            setup.install(self.home, guard=False, check=False)
        self.assertEqual(list(self.home.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
