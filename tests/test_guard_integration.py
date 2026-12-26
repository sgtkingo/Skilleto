"""Opt-in cross-repository tests with a reviewed Guard checkout and inert GitHub archives."""
import io
import json
import os
from dataclasses import replace
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

SOURCE = os.environ.get("SKILLETO_GUARD_SOURCE")
if not SOURCE:
    raise unittest.SkipTest("set SKILLETO_GUARD_SOURCE to the reviewed patched Guard checkout")

sys.path.insert(0, str(Path(SOURCE).resolve(strict=True)))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sdk"))
from skilleto_sdk import CLAUDE, CODEX, Candidate, Core, Refused, Request, SkillsSh, SkillSpector, Verdict
from skilleto_sdk import recovery, state
from skill_gate import cli, realio, scanner_pin
from skill_gate.skilleto_plugin import SkillGuard
from tests.helpers import SHA, real_report
from tests.test_gate import GateTestCase


class Integration(GateTestCase):
    def setUp(self):
        super().setUp()
        # Windows runners may expose the temporary directory using an 8.3 alias.
        self.tmp = self.tmp.resolve(strict=True)
        self.project = self.project.resolve(strict=True)
        self.home = self.tmp / "config"
        self.home.mkdir()
        self.config = self.home / "config.json"
        self.configure()
        self.rt = self.runtime()
        if os.environ.get("SKILLETO_REAL_SCANNER") == "1":
            self.rt = replace(self.rt, scanner_identity=scanner_pin.identify, scanner_runner=realio.scanner_runner)
        self.commands = []
        self.guard = SkillGuard(self.invoke, self.paths.cache)
        self.registry = SkillsSh(fetch=self.fetch)
        self.core = Core(self.home, providers=[self.guard, self.registry])

    def configure(self, recovery="backup"):
        self.config.write_text(json.dumps({
            "v": 2, "security": {"provider": "skill_guard", "checks": {"skillspector": True}},
            "lifecycle": {"provider": "auto", "recovery": recovery}}), encoding="utf-8")

    @staticmethod
    def fetch(url):
        name = url.split("/")[-1]
        return json.dumps({"id": "owner/repo/" + name, "source": "owner/repo", "slug": name,
                           "audits": [{"provider": "Socket", "status": "pass"}]})

    def invoke(self, args):
        self.commands.append(args[0])
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(args, runtime_factory=lambda: self.rt, stdout=out, stderr=err)
        if code == 30:
            raise Refused(err.getvalue())
        return code, out.getvalue()

    def request(self, host=CODEX, name="test"):
        return Request(self.project, host, Candidate("owner/repo", SHA, f"skills/{name}", name))

    def launch(self, argv):
        """Real isolated launcher for local operations, with the same temporary Guard home."""
        self.assertIn(argv[0], ("list", "uninstall"))
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG") if k in os.environ}
        env.update(HOME=str(self.paths.home), USERPROFILE=str(self.paths.home), USER="owner", USERNAME="owner")
        proc = subprocess.run([sys.executable, "-I", str(Path(SOURCE).resolve() / "bin/skill-gate"), *argv],
                              cwd=self.tmp, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.returncode, proc.stdout

    def install(self, req, **kwargs):
        return self.core.install(req, review=Verdict.PASS, approve=lambda _: True, **kwargs)

    def test_passive_scanner_independent_of_guard(self):
        source = self.publish("test")
        def invoke(argv):
            if os.environ.get("SKILLETO_REAL_SCANNER") == "1":
                identity = scanner_pin.identify("skillspector")
                self.assertEqual(identity["commit"], SkillSpector.commit)
                self.assertEqual(identity["repository"], "github.com/nvidia/skillspector")
                code, stdout, _ = realio.scanner_runner(["skillspector", *argv], 300)
                return code, stdout
            if argv == ["--version"]:
                return 0, "SkillSpector v2.13.9"
            report = real_report("clean")
            report["skill"].update(name="test", source=str(source))
            return 0, json.dumps(report)

        scanner = SkillSpector(staged=lambda _: source, invoke=invoke)
        self.assertEqual(scanner.scan(self.request()).verdict, Verdict.PASS)
        self.assertEqual(self.commands, [])

    def test_both_hosts_removal_after_config_change_and_reinstall(self):
        self.publish("test")
        codex, claude = self.request(), self.request(CLAUDE)
        first = self.install(codex, record_pin=True)
        self.configure("atomic")
        second = self.install(claude)
        self.assertEqual(self.commands, ["check", "install"] * 2)
        self.assertEqual(len(self.downloads), 4)  # two checks and Guard's two fresh verifications
        self.assertEqual(first.tree_hash, second.tree_hash)
        self.assertEqual(second.recovery, "atomic")
        lock = self.project / "skill-gate.lock.json"
        entries = json.loads(lock.read_text())["skills"]
        self.assertEqual(set(entries), {"codex:test", "claude-code:test"})
        _, listing = self.launch(["list", "--scope", "project", "--project", str(self.project)])
        self.assertEqual({row["host"] for row in json.loads(listing)["skills"]}, {"codex", "claude-code"})
        self.assertEqual(self.invoke(["audit", "--scope", "project", "--project", str(self.project)])[0], 0)
        manifest = self.project / ".skilleto/skills.json"
        pin = manifest.read_bytes()
        self.assertEqual(json.loads(pin)["skills"]["test"], codex.skill.pin())
        history = self.home / "history.jsonl"
        events = history.read_text(encoding="utf-8")
        self.assertNotIn("sg1-", events)
        self.assertIn("skillspector@2.13.9@", events)
        self.assertIn("Socket pass", events)
        self.config.write_text('{"v":2}', encoding="utf-8")
        restarted = Core(self.home, providers=[self.guard])
        self.assertEqual(restarted.lookup(codex), first)
        (codex.target / "notes.txt").write_bytes(b"edited by user")
        saved = restarted.uninstall(first, approve=lambda plan: plan.current_hash != first.tree_hash)
        self.assertEqual((saved / "notes.txt").read_bytes(), b"edited by user")
        self.assertFalse(codex.target.exists())
        self.assertTrue(claude.target.exists())
        self.assertEqual(json.loads(lock.read_text())["skills"], {"claude-code:test": entries["claude-code:test"]})
        with self.assertRaises(Refused):
            restarted.uninstall(first, approve=lambda _: True)
        with patch.object(self.guard, "invoke", self.launch):
            second_backup = restarted.uninstall(second, approve=lambda _: True)
        self.assertTrue((second_backup / "SKILL.md").is_file())
        self.assertEqual(json.loads(lock.read_text())["skills"], {})
        self.assertEqual(pin, manifest.read_bytes())
        self.configure()
        fresh = self.install(codex)
        self.assertNotEqual(fresh.install_id, first.install_id)
        self.assertEqual(fresh.tree_hash, first.tree_hash)
        self.assertTrue(saved.exists())
        self.assertEqual(history.read_bytes(), (self.project / ".skilleto/history.jsonl").read_bytes())

    def test_block_does_not_call_installer_or_approval(self):
        self.publish("injection")
        req = self.request(name="injection")
        with self.assertRaisesRegex(Refused, "blocked"):
            self.core.install(req, review=Verdict.PASS, approve=lambda _: self.fail("unexpected approval"))
        self.assertEqual(self.commands, ["check"])
        self.assertFalse(req.target.exists())

    def test_guard_review_with_high_is_blocked_by_skilleto(self):
        self.publish("frontmatter-hooks")
        req = self.request(name="frontmatter-hooks")
        with self.assertRaises(Refused):
            self.install(req, mitigated=True)
        self.assertEqual(self.commands, ["check"])

    def test_review_needs_mitigation_and_approval(self):
        self.publish("noisy-legit")
        req = self.request(name="noisy-legit")
        with self.assertRaisesRegex(Refused, "unresolved"):
            self.install(req)
        with self.assertRaisesRegex(Refused, "not approved"):
            self.core.install(req, review=Verdict.PASS, mitigated=True, approve=lambda _: False)
        self.assertFalse(req.target.exists())
        receipt = self.install(req, mitigated=True)
        self.assertTrue(self.guard.verify(receipt)["accept_review"])

    def test_bad_evidence_is_never_authority(self):
        self.publish("test")
        req = self.request()
        code, raw = self.invoke(["check", *self.guard._source(req.skill)])
        self.assertEqual(code, 0)
        good = json.loads(raw)
        for override in ({"sha": "a" * 40}, {"tree_hash": "0" * 64}, {"scanners": []},
                         {"verdict": "REVIEW"}, {"verdict": "BLOCK"}, {"quarantine": str(self.home)},
                         {"findings": [{"rule": "x", "category": "other", "severity": "HIGH", "message": "x"}]}):
            with self.subTest(field=next(iter(override))), self.assertRaises(Refused):
                self.guard.invoke = lambda args: (code, json.dumps({**good, **override}))
                self.install(req)
        self.assertFalse(req.target.exists())

    def test_change_during_approval_and_failed_lock_commit(self):
        self.publish("test")
        req = self.request()
        receipt = self.install(req)
        def edit(_):
            (req.target / "edit").write_bytes(b"keep")
            return True

        with self.assertRaisesRegex(Refused, "plan changed"):
            self.core.uninstall(receipt, approve=edit)
        with patch("skill_gate.gate.save_lock", side_effect=OSError("test failure")), self.assertRaises(Refused):
            self.core.uninstall(receipt, approve=lambda _: True)
        self.assertEqual((req.target / "edit").read_bytes(), b"keep")
        self.assertEqual(self.core.lookup(req), receipt)
        self.assertEqual(json.loads((self.home / "history.jsonl").read_text().splitlines()[-1])["event"], "failed")

    def test_lock_mismatch_after_restart_is_not_a_removal_permit(self):
        self.publish("test")
        req = self.request()
        receipt = self.install(req)
        path = self.project / "skill-gate.lock.json"
        lock = json.loads(path.read_text())
        lock["skills"]["codex:test"]["backup"] = str(self.home)
        path.write_text(json.dumps(lock))
        with self.assertRaises(Refused):
            self.core.lookup(req)
        with self.assertRaises(Refused):
            self.core.uninstall(receipt, approve=lambda _: self.fail("unexpected approval"))
        self.assertTrue(req.target.exists())
        self.assertEqual(self.commands, ["check", "install"])

    def test_upgrading_provider_and_scanner_preserves_original_evidence(self):
        self.publish("test")
        req = self.request()
        receipt = self.install(req)
        next_scanner = {"name": "skillspector", "version": "2.14.0", "commit": "f" * 40}
        self.guard.version = "0.2.0"
        restarted = Core(self.home, providers=[self.guard])
        with patch("skill_gate.skilleto_plugin.SCANNER", next_scanner):
            self.assertEqual(restarted.lookup(req), receipt)
            path = self.project / "skill-gate.lock.json"
            original = path.read_bytes()
            data = json.loads(original)
            entry = data["skills"]["codex:test"]
            self.assertEqual(entry["install_id"], receipt.install_id)
            for change in ({"scanners": [next_scanner]}, {"install_id": "a" * 32},
                           {"verdict": "REVIEW", "accept_review": True}):
                data["skills"]["codex:test"] = {**entry, **change}
                path.write_text(json.dumps(data))
                with self.assertRaises(Refused):
                    restarted.lookup(req)
            path.write_bytes(original)
            self.assertTrue(restarted.uninstall(receipt, approve=lambda _: True).is_dir())

    def test_guard_ledger_failure_preserves_committed_outcome(self):
        self.publish("test")
        req = self.request()
        with patch("skill_gate.gate.append_ledger", side_effect=OSError("test failure")), self.assertLogs("skilleto_sdk"):
            receipt = self.install(req)
            self.assertEqual(self.core.last_warnings, ("ledger_write_failed",))
            self.assertEqual(self.core.lookup(req), receipt)
            backup = self.core.uninstall(receipt, approve=lambda _: True)
            self.assertTrue((backup / "SKILL.md").exists())
        events = [json.loads(line) for line in (self.home / "history.jsonl").read_text().splitlines()]
        self.assertEqual([e["event"] for e in events], ["install", "uninstall"])
        self.assertTrue(all(e["warnings"] == ["ledger_write_failed"] for e in events))
        with self.assertRaisesRegex(Refused, "no active"):
            self.core.lookup(req)

    def test_empty_ledger_and_unrelated_peer_commit(self):
        self.publish("test")
        ledger = self.project / "skills-ledger.md"
        ledger.touch()
        def interleaved(argv):
            result = self.invoke(argv)
            if argv[0] == "install":
                with patch.object(self.guard, "invoke", self.invoke):
                    self.install(self.request(CLAUDE))
            return result
        self.guard.invoke = interleaved
        receipt = self.install(self.request())
        self.assertFalse(self.core.last_warnings)
        self.assertEqual(self.core.lookup(self.request()), receipt)
        self.assertEqual(ledger.read_text().count("| install |"), 2)

    def test_forget_requires_missing_target_both_histories_and_approval(self):
        self.publish("test")
        req = self.request()
        receipt = self.install(req, record_pin=True)
        with self.assertRaises(Refused):
            self.core.forget_missing(receipt, approve=lambda _: True)
        saved = self.tmp / "original"
        req.target.rename(saved)
        with self.assertRaisesRegex(Refused, "missing target"):
            self.core.uninstall(receipt, approve=lambda _: True)
        with self.assertRaises(Refused):
            self.core.forget_missing(receipt, approve=lambda _: False)
        def restore(_):
            saved.rename(req.target)
            return True
        with self.assertRaises(Refused):
            self.core.forget_missing(receipt, approve=restore)
        req.target.rename(saved)
        self.core.forget_missing(receipt, approve=lambda _: True)
        self.assertTrue((saved / "SKILL.md").exists())
        self.assertTrue((self.project / ".skilleto/skills.json").exists())
        self.assertEqual(json.loads((self.home / "history.jsonl").read_text().splitlines()[-1])["event"], "forget")
        self.assertNotEqual(self.install(req).install_id, receipt.install_id)

    def test_old_writer_is_refused_before_any_approval(self):
        self.guard.version = "0.1.3+skilleto.1"
        self.guard.project_protocol = None
        self.guard.verify_absent = None
        with self.assertRaisesRegex(Refused, "incompatible Guard"):
            self.core.install(self.request(), review=Verdict.PASS, approve=lambda _: self.fail("unexpected approval"))
        self.assertFalse(self.commands)
        self.assertFalse((self.home / "pending").exists())

    def test_legacy_receipts_can_be_removed_or_forgotten(self):
        self.publish("test")
        for host in (CODEX, CLAUDE):
            req = self.request(host)
            receipt = self.install(req)
            path = req.project / "skill-gate.lock.json"
            lock = json.loads(path.read_bytes())
            lock["version"] = 1
            del lock["skills"][self.guard.lock(req)[1]]["install_id"]
            if host == CLAUDE:
                lock["skills"]["test"] = lock["skills"].pop("claude-code:test")
            path.write_text(json.dumps(lock), encoding="utf-8")
            for history in state.histories(req, self.home):
                records = [json.loads(line) for line in history.read_bytes().splitlines()]
                records[-1].update(installer_version="0.1.3+skilleto.1", gate_version="0.1.3+skilleto.1")
                if host == CLAUDE:
                    records[-1]["lock"]["key"] = "test"
                history.write_bytes(b"".join(json.dumps(r).encode() + b"\n" for r in records))
            old = self.core.lookup(req)
            self.assertEqual(old, replace(receipt, installer_version="0.1.3+skilleto.1"))
            if host == CODEX:
                self.core.uninstall(old, approve=lambda _: True)
            else:
                req.target.rename(self.tmp / "original")
                self.core.forget_missing(old, approve=lambda _: True)
            self.guard.verify_absent(req)

    def test_preview_v2_legacy_claude_key_survives_peer_and_removal(self):
        self.publish("test")
        req = self.request(CLAUDE)
        receipt = self.install(req)
        path = req.project / "skill-gate.lock.json"
        lock = json.loads(path.read_bytes())
        lock["skills"]["test"] = lock["skills"].pop("claude-code:test")
        path.write_text(json.dumps(lock), encoding="utf-8")
        for history in state.histories(req, self.home):
            event = json.loads(history.read_bytes())
            event.update(installer_version="0.1.3+skilleto.2", gate_version="0.1.3+skilleto.2")
            event["lock"]["key"] = "test"
            history.write_bytes(json.dumps(event).encode() + b"\n")
        old = self.core.lookup(req)
        self.assertEqual(old.install_id, receipt.install_id)
        self.assertEqual(json.loads(path.read_bytes()), lock)
        peer = self.install(self.request(CODEX))
        self.assertEqual(set(json.loads(path.read_bytes())["skills"]), {"claude-code:test", "codex:test"})
        self.assertEqual(self.core.lookup(req), old)
        self.core.uninstall(old, approve=lambda _: True)
        self.assertEqual(self.core.lookup(self.request(CODEX)), peer)
        self.core.uninstall(peer, approve=lambda _: True)
        self.assertEqual(json.loads(path.read_bytes()), {"version": 2, "skills": {}})

    def test_trusted_cache_root_may_be_redirected(self):
        self.publish("test")
        alias = self.tmp / "alias"
        self.paths.cache.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(self.paths.cache), str(alias))
        else:
            self.make_symlink(self.paths.cache, alias)
        self.rt = replace(self.rt, paths=replace(self.paths, cache=alias))
        guard = SkillGuard(self.invoke, alias)
        self.assertEqual(guard.check(self.request()).verdict, Verdict.PASS)
        with self.assertRaises(Refused):
            SkillGuard(self.invoke, Path("relative"))

    def test_live_writer_excludes_reconcile(self):
        self.publish("test")
        req = self.request()
        second = Core(self.home, providers=[self.guard])
        def reenter(argv):
            result = self.invoke(argv)
            if argv[0] == "install":
                with self.assertRaisesRegex(Refused, "active"):
                    second.reconcile(req, approve=lambda _: True)
            return result
        self.guard.invoke = reenter
        receipt = self.install(req)
        self.assertEqual(second.lookup(req), receipt)
        for path in state.histories(req, self.home):
            self.assertEqual(len(path.read_bytes().splitlines()), 1)

    def test_interrupted_before_provider_commit(self):
        self.publish("test")
        req = self.request()
        def cancel(method, operation):
            with patch.object(self.guard, method, side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                operation()
            journal = recovery.journal(self.home, req)
            with self.assertRaisesRegex(Refused, "not approved"):
                self.core.reconcile(req, approve=lambda _: False)
            self.assertTrue(journal.exists())
            self.core.reconcile(req, approve=lambda p: p["resolution"] == "abandon_uncommitted")
            self.assertFalse(journal.exists())
        cancel("install", lambda: self.install(req))
        receipt = self.install(req)
        cancel("uninstall", lambda: self.core.uninstall(receipt, approve=lambda _: True))
        req.target.rename(self.tmp / "saved")
        cancel("forget_missing", lambda: self.core.forget_missing(receipt, approve=lambda _: True))
        self.core.forget_missing(receipt, approve=lambda _: True)

    def test_verified_archive_with_original_lock_requires_separate_forget(self):
        self.publish("test")
        req = self.request()
        receipt = self.install(req)
        def interrupt(plan):
            plan.backup.parent.mkdir(parents=True, exist_ok=True)
            req.target.rename(plan.backup)
            raise KeyboardInterrupt
        with patch.object(self.guard, "uninstall", side_effect=interrupt), self.assertRaises(KeyboardInterrupt):
            self.core.uninstall(receipt, approve=lambda _: True)
        saved, = (self.project / ".skilleto/backups").iterdir()
        (saved / "edit").write_bytes(b"unexpected")
        with self.assertRaisesRegex(Refused, "archive"):
            self.core.reconcile(req, approve=lambda _: True)
        (saved / "edit").unlink()
        result = self.core.reconcile(req, approve=lambda p: p["resolution"] == "archive_only")
        self.assertEqual(self.project / result["backup"], saved)
        self.assertEqual(result["event"], "failed")
        self.assertEqual(self.core.lookup(req), receipt)
        self.core.forget_missing(receipt, approve=lambda _: True)
        self.assertTrue(saved.exists())

    def test_pin_interruption_and_later_edits_preserve_original_hash(self):
        self.publish("test")
        req = self.request()
        with patch.object(state, "record_pin", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.install(req, record_pin=True)
        original = state.snapshot(req.target)[0]
        (req.target / "owner.txt").write_bytes(b"keep")
        plan = self.core.reconcile(req, approve=lambda p: p["modified"] and p["pin_unverified"])
        self.assertEqual(plan["files"], {})
        self.assertEqual(self.core.lookup(req).tree_hash, original)
        self.assertEqual(self.core.last_warnings, ("pin_unverified",))
        self.assertFalse((req.project / ".skilleto/skills.json").exists())
        self.assertTrue((req.target / "owner.txt").exists())

    def test_pin_warning_and_history_without_trailing_newline(self):
        self.publish("test")
        req = self.request()
        for path in state.histories(req, self.home):
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'{"event":"other"}')
        with patch.object(state, "record_pin", side_effect=OSError("interrupted")), self.assertLogs("skilleto_sdk"):
            receipt = self.install(req, record_pin=True)
        self.assertEqual(self.core.last_warnings, ("pin_unverified",))
        self.assertEqual(self.core.lookup(req), receipt)
        for path in state.histories(req, self.home):
            _, last = path.read_bytes().splitlines()
            self.assertEqual(json.loads(last)["warnings"], ["pin_unverified"])
            self.assertTrue(json.loads(last)["record_pin"])

    def test_approval_callback_cannot_replace_the_original_lock(self):
        self.publish("test")
        req = self.request()
        receipt = self.install(req)
        def alter(plan):
            plan.approved_lock["installed_at"] = "changed"
            path = req.project / "skill-gate.lock.json"
            lock = json.loads(path.read_bytes())
            lock["skills"]["codex:test"] = plan.approved_lock
            path.write_text(json.dumps(lock), encoding="utf-8")
            return True
        with self.assertRaisesRegex(Refused, "lock"):
            self.core.uninstall(receipt, approve=alter)
        self.assertTrue(req.target.exists())

    def test_reconcile_one_missing_history_without_replaying_provider(self):
        self.publish("test")
        req = self.request()
        append = state.append
        def project_only(request, home, item):
            append(request, home, item, paths=state.histories(request, home)[:1])
            raise Refused("simulated partial write")
        for action in ("install", "uninstall", "install", "forget"):
            with patch.object(state, "append", side_effect=project_only), self.assertRaisesRegex(Refused, "partial"):
                if action == "install":
                    self.install(req)
                elif action == "forget":
                    req.target.rename(self.tmp / "saved")
                    self.core.forget_missing(self.core.lookup(req), approve=lambda _: True)
                else:
                    self.core.uninstall(self.core.lookup(req), approve=lambda _: True)
            before = list(self.commands)
            restarted = Core(self.home, providers=[self.guard])
            with self.assertRaisesRegex(Refused, "not approved"):
                restarted.reconcile(req, approve=lambda _: False)
            self.assertEqual(restarted.reconcile(req, approve=lambda item: item["event"] == action)["event"], action)
            self.assertEqual(before, self.commands)
            self.assertEqual((self.project / ".skilleto/history.jsonl").read_bytes(),
                             (self.home / "history.jsonl").read_bytes())
            with self.assertRaisesRegex(Refused, "no pending"):
                restarted.reconcile(req, approve=lambda _: True)


if __name__ == "__main__":
    unittest.main()
