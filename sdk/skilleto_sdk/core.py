"""Thin host API. The caller supplies trusted providers and explicit consent callbacks."""
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from uuid import uuid4

from . import state
from .config import Settings
from .contracts import (API_VERSION, Candidate, Evidence, Proposal, Provider, Receipt, Refused,
                        Removal, Request, Verdict, segment)


def validate(result):
    if (not isinstance(result, Evidence) or not isinstance(result.verdict, Verdict)
            or not isinstance(result.findings, tuple) or not isinstance(result.scanners, tuple)
            or not all(isinstance(s, str) for s in result.findings + result.scanners)):
        raise Refused("invalid provider evidence")
    return result


class Core:
    def __init__(self, home: Path, *, providers: Iterable[Provider] = ()):
        self.home = state.safe(home)
        self.providers = {}
        for provider in providers:
            if (type(provider.api_version) is not int or provider.api_version != API_VERSION
                    or not segment(provider.id) or provider.id in self.providers):
                raise Refused("incompatible or duplicate provider")
            self.providers[provider.id] = provider

    def _provider(self, name, operation):
        provider = self.providers.get(name)
        if not callable(getattr(provider, operation, None)):
            raise Refused(f"{name} cannot perform {operation}")
        return provider

    def _settings(self, request):
        root = state.safe(request.project)
        if (not root.is_dir() or root in (Path.home().resolve(), Path(root.anchor))
                or self.home.is_relative_to(root) or root.is_relative_to(self.home)):
            raise Refused("require distinct absolute project and user configuration directories")
        state.safe(request.target)
        return Settings.load(self.home)

    def discover(self, query: str) -> Iterator[Candidate]:
        for reg in Settings.load(self.home).registries:
            if reg.discovery:
                for candidate in self._provider(reg.id, "search").search(query):
                    if not isinstance(candidate, Candidate):
                        raise Refused("invalid registry candidate")
                    yield candidate

    def install(self, request: Request, *, review: Verdict, approve: Callable[[Proposal], bool],
                record_pin: bool = False, mitigated: bool = False) -> Receipt:
        """Review is the host's independent verdict. No write before approve(proposal) is True."""
        cfg = self._settings(request)
        if not isinstance(review, Verdict) or review == Verdict.BLOCK or type(record_pin) is not bool:
            raise Refused("source review blocked or missing")
        if request.target.exists():
            raise Refused("target occupied")
        for path in state.histories(request, self.home):
            state.safe(path)
        if state.active(request, self.home):
            raise Refused("install history still active")
        original = state.manifest(request)
        audits = []
        verdict = review
        if cfg.registry_audits:
            for reg in cfg.registries:
                if reg.audits:
                    result = validate(self._provider(reg.id, "audit").audit(request.skill))
                    summary = ", ".join(result.findings)
                    audits.append(f"{reg.id}: {summary or result.verdict.name}")
                    if result.verdict == Verdict.BLOCK and cfg.audit_fail == "block":
                        raise Refused(f"{reg.id} blocked the candidate ({summary})")
                    verdict = max(verdict, min(result.verdict, Verdict.REVIEW))
        name = cfg.lifecycle
        if name == "auto":
            name = "native" if cfg.security == "passive_local" else cfg.security
        if cfg.security == "skill_guard" and name != cfg.security:
            raise Refused("Guard requires its own writer")
        writer = self._provider(name, "install")
        for operation in ("lock", "verify", "uninstall"):
            self._provider(name, operation)
        if not isinstance(getattr(writer, "version", None), str) or not writer.version:
            raise Refused("missing installer version")
        if cfg.recovery not in getattr(writer, "recoveries", ("backup",)):
            raise Refused("installer does not support requested recovery")
        writer.lock(request)
        if cfg.security == "passive_local":
            if name == "skill_guard":
                raise Refused("Guard writes require Guard checks")
            check = (self._provider("skillspector", "scan").scan(request) if cfg.skillspector
                     else Evidence(Verdict.PASS))
        else:
            check = self._provider(cfg.security, "check").check(request)
        verdict = max(verdict, validate(check).verdict)
        if verdict == Verdict.BLOCK or (verdict == Verdict.REVIEW and mitigated is not True):
            raise Refused("blocked or unresolved findings")
        plan = Proposal(request, cfg.security, name, cfg.recovery, check, verdict, tuple(audits), record_pin)
        if approve(plan) is not True:
            raise Refused("install not approved")
        if (self._settings(request) != cfg or request.target.exists() or state.manifest(request) != original
                or state.active(request, self.home)):
            raise Refused("policy or project changed after review")
        tx = uuid4().hex
        receipt = Receipt(request, name, cfg.recovery, check.tree_hash, tx)
        try:
            writer.install(plan)
            digest, hashes = state.snapshot(request.target)
            if check.tree_hash and check.tree_hash != digest:
                raise Refused("unexpected installed content")
            receipt = Receipt(request, name, cfg.recovery, digest, tx)
            writer.verify(receipt)
        except Exception:
            left = [request.target.relative_to(request.project).as_posix()] if request.target.exists() else []
            state.append(request, self.home, state.event(receipt, writer, "failed", tx, left=left))
            raise
        guard = ({"gate_version": writer.version, "gate_verdict": check.verdict.name}
                 if cfg.security == "skill_guard" else {})
        item = state.event(receipt, writer, "install", tx, security_provider=cfg.security,
                           scanners=check.scanners, risk="LOW" if verdict == Verdict.PASS else "MEDIUM",
                           audits=audits, verdict=verdict.name, authorization="approved by host callback",
                           files={(request.target / f).relative_to(request.project).as_posix(): h
                                  for f, h in hashes.items()}, **guard)
        try:
            if record_pin:
                state.record_pin(request, original)
        finally:
            state.append(request, self.home, item)
        return receipt

    def lookup(self, request: Request) -> Receipt:
        """Recover the original writer after a restart. Validate both ledgers and the provider lock."""
        self._settings(request)
        receipt = state.active(request, self.home)
        if receipt is None:
            raise Refused("no active install")
        provider = self._provider(receipt.lifecycle, "verify")
        state.require_active(receipt, provider, self.home)
        provider.verify(receipt)
        return receipt

    def uninstall(self, receipt: Receipt, *, approve: Callable[[Removal], bool]) -> Path:
        request = receipt.request
        config = self._settings(request)
        provider = self._provider(receipt.lifecycle, "uninstall")
        state.require_active(receipt, provider, self.home)
        approved_lock = provider.verify(receipt)
        original = state.manifest(request)
        digest, _ = state.snapshot(request.target)
        tx = uuid4().hex
        backup = state.safe(request.project / ".skilleto/backups" / f"{tx}-{request.skill.name}")
        removal = Removal(receipt, digest, backup)
        if approve(removal) is not True:
            raise Refused("removal not approved")
        if (self._settings(request) != config or state.snapshot(request.target)[0] != digest
                or state.safe(backup).exists()):
            raise Refused("removal plan changed")
        state.require_active(receipt, provider, self.home)
        if provider.verify(receipt) != approved_lock or state.manifest(request) != original:
            raise Refused("lock or manifest changed")
        try:
            provider.uninstall(removal)
            if state.safe(request.target).exists() or state.snapshot(backup)[0] != digest:
                raise Refused("removal or backup verification failed")
        except Exception:
            left = [p.relative_to(request.project).as_posix() for p in (request.target, backup) if p.exists()]
            state.append(request, self.home, state.event(receipt, provider, "failed", tx, left=left))
            raise
        state.append(request, self.home, state.event(
            receipt, provider, "uninstall", tx, install_id=receipt.install_id,
            backup=backup.relative_to(request.project).as_posix()))
        return backup
