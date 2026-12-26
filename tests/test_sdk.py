"""Provider contracts and Skilleto-owned state. No external tools or network."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sdk"))
from skilleto_sdk import (CODEX, Candidate, Core, Evidence, Refused, Request, Settings,
                          SkillsSh, SkillSpector, Verdict)
from skilleto_sdk.state import snapshot


class TestWriter:
    """Small supervised writer for contract tests, never registered by the library."""
    id, api_version, version = "native", 1, "test"
    installer = "skills"

    def lock(self, req):
        return "skills-lock.json", req.skill.name

    def install(self, proposal):
        target = proposal.request.target
        target.mkdir(parents=True)
        (target / "SKILL.md").write_bytes(b"fixture")
        self.installed = proposal.request

    def verify(self, receipt):
        if self.installed != receipt.request:
            raise Refused("unexpected request")

    def uninstall(self, removal):
        removal.backup.parent.mkdir(parents=True)
        removal.receipt.request.target.rename(removal.backup)


class Scanner:
    id, api_version = "skillspector", 1

    def __init__(self):
        self.calls = 0

    def scan(self, request):
        self.calls += 1
        return Evidence(Verdict.REVIEW, ("review",))


class SDK(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.home = root / "home"
        self.home.mkdir()
        project = root / "project"
        project.mkdir()
        self.skill = Candidate("owner/repo", "b" * 40, "skills/demo", "demo")
        self.req = Request(project, CODEX, self.skill)
        self.writer, self.scanner = TestWriter(), Scanner()
        self.urls = []
        self.record = {"provider": "Socket", "status": "pass"}
        self.registry = SkillsSh(fetch=self.fetch, search=lambda _: [self.skill])
        self.core = Core(self.home, providers=[self.writer, self.scanner, self.registry])

    def fetch(self, url):
        self.urls.append(url)
        return json.dumps({"id": "owner/repo/demo", "source": "owner/repo", "slug": "demo",
                           "audits": [self.record]})

    def config(self, **security):
        (self.home / "config.json").write_text(json.dumps({"v": 2, "security": security}))

    def registrations(self, entries):
        (self.home / "registries.json").write_text(json.dumps({"v": 1, "registries": entries}))

    def install(self, **kwargs):
        return self.core.install(self.req, review=Verdict.PASS, approve=lambda _: True, **kwargs)

    def test_default_native_and_explicit_pinning(self):
        self.assertEqual(Settings.load(self.home), Settings())
        receipt = self.install(record_pin=True)
        self.assertEqual(self.urls, ["https://skills.sh/api/v1/skills/audit/owner%2Frepo/demo"])
        self.assertEqual(self.scanner.calls, 0)
        self.assertEqual(receipt.tree_hash, snapshot(self.req.target)[0])
        self.assertEqual(receipt.lifecycle, "native")
        self.assertEqual(json.loads((self.req.project / ".skilleto/skills.json").read_text())["skills"],
                         {"demo": self.skill.pin()})
        self.assertEqual(self.core.lookup(self.req), receipt)
        with self.assertRaises(Refused):
            self.install()
        self.config(provider="skill_guard")
        saved = self.core.uninstall(receipt, approve=lambda _: True)
        self.assertTrue((saved / "SKILL.md").exists())
        with self.assertRaises(Refused):
            self.core.lookup(self.req)

    def test_switches_are_independent(self):
        self.registrations({"skills_sh": {"discovery": False, "audits": True}})
        self.assertEqual(list(self.core.discover("query")), [])
        self.config(checks={"skillspector": True, "registry_audits": False})
        with self.assertRaisesRegex(Refused, "unresolved"):
            self.install()
        self.assertEqual(self.scanner.calls, 1)
        self.assertEqual(self.urls, [])
        self.assertFalse(self.req.target.exists())
        self.install(mitigated=True)
        self.assertFalse((self.req.project / ".skilleto/skills.json").exists())

    def test_registry_selection_order_and_disabled_entries(self):
        class Second:
            id, api_version = "local", 1
            def search(provider, query):
                return [Candidate("org/repo", "a" * 40, "other", "other")]

        core = Core(self.home, providers=[self.registry, Second(), self.writer])
        self.registrations({"skills_sh": {"audits": False}, "local": {"priority": 150, "audits": False},
                            "unknown": {"enabled": False}})
        self.assertEqual([r.name for r in core.discover("query")], ["other", "demo"])
        core.install(self.req, review=Verdict.PASS, approve=lambda _: True)
        self.assertEqual(self.urls, [])

    def test_strict_audit_precedes_scanner_including_project_config(self):
        self.config(checks={"skillspector": True})
        metadata = self.req.project / ".skilleto"
        metadata.mkdir()
        (metadata / "config.json").write_text('{"v":2,"security":{"checks":{"registry_audits":false}}}')
        self.record.update(riskLevel="HIGH")
        with self.assertRaisesRegex(Refused, "skills_sh blocked"):
            self.install(mitigated=True)
        self.assertEqual(self.scanner.calls, 0)
        self.assertFalse(self.req.target.exists())

    def test_registry_review_never_downgrades_independent_block(self):
        self.config(audit_fail="review")
        self.record.update(status="fail")
        with self.assertRaisesRegex(Refused, "unresolved"):
            self.install()
        with self.assertRaises(Refused):
            self.core.install(self.req, review=Verdict.BLOCK, mitigated=True, approve=lambda _: True)
        with self.assertRaisesRegex(Refused, "not approved"):
            self.core.install(self.req, review=Verdict.PASS, mitigated=True, approve=lambda _: 1)
        result = self.install(mitigated=True)
        self.assertEqual(result.lifecycle, "native")

    def test_malformed_and_mismatched_registry_data(self):
        for text in ("{}", '{"id":"other","audits":[]}', "null", '{"audits":0,"audits":[]}'):
            with self.subTest(text=text), self.assertRaises(Refused):
                SkillsSh(fetch=lambda _: text).audit(self.skill)
        self.record.update(status="warn")
        self.assertEqual(self.registry.audit(self.skill).verdict, Verdict.REVIEW)
        self.record.update(status="unknown")
        with self.assertRaises(Refused):
            self.install()

    def test_v1_is_read_only_conservative_migration(self):
        path = self.home / "config.json"
        for old in ("prefer", "require"):
            text = json.dumps({"v": 1, "skill_gate": old, "audit_fail": "review"})
            path.write_text(text)
            self.assertEqual(Settings.load(self.home).security, "skill_guard")
            with self.assertRaises(Refused):
                self.install()
            self.assertEqual(path.read_text(), text)
        self.assertFalse(self.req.target.exists())

    def test_invalid_configuration_and_unknown_provider(self):
        path = self.home / "config.json"
        for text in ('{"v":2,"v":2}', '{"v":true}', '{"v":2,"lifecycle":{"recovery":"delete"}}',
                     '{"v":2,"security":{"checks":{"registry_audits":0}}}', '{"v":2,"unknown":"x"}',
                     '{"v":2,"security":{"provider":"missing"}}',
                     '{"v":2,"security":{"provider":"skill_guard"},"lifecycle":{"provider":"native"}}'):
            path.write_text(text)
            with self.subTest(text=text), self.assertRaises(Refused):
                self.install()
        self.assertFalse(self.req.target.exists())

    def test_incompatible_recovery_is_never_silently_downgraded(self):
        (self.home / "config.json").write_text('{"v":2,"lifecycle":{"recovery":"atomic"}}')
        with self.assertRaisesRegex(Refused, "recovery"):
            self.install()
        self.assertFalse(self.req.target.exists())

    def test_standalone_scan_requires_complete_evidence(self):
        source = self.home.parent / "staging"
        source.mkdir()
        (source / "SKILL.md").write_bytes(b"fixture")
        risk = {"recommendation": "SAFE", "severity": "LOW", "max_issue_severity": "NONE"}
        sample = {"risk_assessment": risk, "skill": {"name": "demo", "source": str(source)},
                  "execution_successful": True, "issues": [], "suppressed_count": 0, "suppressed": [],
                  "metadata": {"llm_requested": False, "skillspector_version": "2.13.9"},
                  "analysis_completeness": {"is_complete": True, "status": "complete", "execution_successful": True,
                                            "partially_inspected_files": 0, "entirely_uninspected_files": 0,
                                            "scope_exclusions": [], "ledger_exceptions": []}}

        def invoke(argv):
            if argv == ["--version"]:
                return 0, "SkillSpector v2.13.9"
            self.assertEqual(argv, ["scan", str(source), "--no-llm", "--format", "json"])
            return 0, json.dumps(sample)

        scanner = SkillSpector(staged=lambda _: source, invoke=invoke)
        self.assertEqual(scanner.scan(self.req).verdict, Verdict.PASS)
        risk.update(max_issue_severity="MEDIUM")
        self.assertEqual(scanner.scan(self.req).verdict, Verdict.REVIEW)
        risk.update(max_issue_severity="HIGH")
        self.assertEqual(scanner.scan(self.req).verdict, Verdict.BLOCK)
        sample.update(suppressed_count=1)
        with self.assertRaises(Refused):
            scanner.scan(self.req)

    def test_provider_registration_fails_closed(self):
        with self.assertRaises(Refused):
            Core(self.home, providers=[self.registry, self.registry])
        self.writer.api_version = 2
        with self.assertRaises(Refused):
            Core(self.home, providers=[self.writer])
        with self.assertRaises(Refused):
            Core(self.home).install(self.req, review=Verdict.PASS, approve=lambda _: True)

    def test_approval_is_bound_to_policy_and_target(self):
        def changed(_):
            self.config(provider="skill_guard")
            return True

        with self.assertRaisesRegex(Refused, "changed"):
            self.core.install(self.req, review=Verdict.PASS, approve=changed)
        self.assertFalse(self.req.target.exists())

    def test_missing_or_corrupt_history_prevents_removal(self):
        receipt = self.install()
        (self.home / "history.jsonl").write_text("{}\n")
        with self.assertRaisesRegex(Refused, "disagree"):
            self.core.uninstall(receipt, approve=lambda _: True)
        self.assertTrue(self.req.target.is_dir())

    def test_bad_pins_and_overlapping_home(self):
        for name in ("..", "CON", "x/y", "x:y", "skilleto"):
            with self.assertRaises(Refused):
                Candidate("o/r", "a" * 40, "x", name)
        with self.assertRaises(Refused):
            Core(self.req.project / ".skilleto").install(self.req, review=Verdict.PASS, approve=lambda _: True)


if __name__ == "__main__":
    unittest.main()
