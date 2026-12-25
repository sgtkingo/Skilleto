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
from skill_gate import cli, realio, scanner_pin
from skill_gate.skilleto_plugin import SkillGuard
from tests.helpers import SHA, real_report
from tests.test_gate import GateTestCase


class Integration(GateTestCase):
    def setUp(self):
        super().setUp()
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

    def request(self, host=CODEX, name="clean"):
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
        source = self.publish("clean")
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
            report["skill"].update(name="clean", source=str(source))
            return 0, json.dumps(report)

        scanner = SkillSpector(staged=lambda _: source, invoke=invoke)
        self.assertEqual(scanner.scan(self.request()).verdict, Verdict.PASS)
        self.assertEqual(self.commands, [])

    def test_both_hosts_removal_after_config_change_and_reinstall(self):
        self.publish("clean")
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
        self.assertEqual(set(entries), {"codex:clean", "clean"})
        _, listing = self.launch(["list", "--scope", "project", "--project", str(self.project)])
        self.assertEqual({row["host"] for row in json.loads(listing)["skills"]}, {"codex", "claude-code"})
        self.assertEqual(self.invoke(["audit", "--scope", "project", "--project", str(self.project)])[0], 0)
        manifest = self.project / ".skilleto/skills.json"
        pin = manifest.read_bytes()
        self.assertEqual(json.loads(pin)["skills"]["clean"], codex.skill.pin())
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
        self.assertEqual(json.loads(lock.read_text())["skills"], {"clean": entries["clean"]})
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
        self.publish("clean")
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
        self.publish("clean")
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
        self.publish("clean")
        req = self.request()
        receipt = self.install(req)
        path = self.project / "skill-gate.lock.json"
        lock = json.loads(path.read_text())
        lock["skills"]["codex:clean"]["backup"] = str(self.home)
        path.write_text(json.dumps(lock))
        with self.assertRaises(Refused):
            self.core.lookup(req)
        with self.assertRaises(Refused):
            self.core.uninstall(receipt, approve=lambda _: self.fail("unexpected approval"))
        self.assertTrue(req.target.exists())
        self.assertEqual(self.commands, ["check", "install"])


if __name__ == "__main__":
    unittest.main()
