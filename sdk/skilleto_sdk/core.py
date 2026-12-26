"""Thin host API. The caller supplies trusted providers and explicit consent callbacks."""
from collections.abc import Callable, Iterable, Iterator
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import replace
import logging
from pathlib import Path
from uuid import uuid4

from . import recovery, state
from .config import Settings
from .contracts import (API_VERSION, Candidate, Evidence, MissingEntry, Proposal, Provider, Receipt, Refused,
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
        self.last_warnings = ()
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
        if (name == "skill_guard" and
                (getattr(provider, "project_protocol", None) != 2 or
                 any(not callable(getattr(provider, method, None)) for method in
                     ("lock", "check", "install", "verify", "verify_absent", "uninstall", "forget_missing")))):
            raise Refused("incompatible Guard project protocol")
        return provider

    def _operation(self, request, name):
        return recovery.exclusive(self.home, request) if name == "skill_guard" else nullcontext()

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
        self.last_warnings = ()
        cfg = self._settings(request)
        self._require_idle(request)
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
        lock = writer.lock(request)
        if name == "skill_guard" and lock != ("skill-gate.lock.json", f"{request.host.id}:{request.skill.name}"):
            raise Refused("Guard writer requires host-qualified v2 lock keys")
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
        tx = uuid4().hex
        plan = Proposal(request, cfg.security, name, cfg.recovery, check, verdict, tuple(audits), record_pin, tx)
        if approve(deepcopy(plan)) is not True:
            raise Refused("install not approved")
        with self._operation(request, name):
            self._require_idle(request)
            if (self._settings(request) != cfg or request.target.exists() or state.manifest(request) != original
                    or state.active(request, self.home)):
                raise Refused("policy or project changed after review")
            receipt = Receipt(request, name, cfg.recovery, check.tree_hash, tx, writer.version, check.scanners,
                              check.verdict.name if cfg.security == "skill_guard" else None)
            item = state.event(receipt, writer, "install", tx, security_provider=cfg.security,
                               risk="LOW" if verdict == Verdict.PASS else "MEDIUM", audits=audits,
                               verdict=verdict.name, authorization="approved by host callback")
            if cfg.security == "skill_guard":
                item.update(gate_version=writer.version, record_pin=record_pin, findings_digest=check.findings_digest)
            pending = recovery.begin(self.home, receipt, item)
            try:
                warnings = writer.install(plan)
                digest, hashes = state.snapshot(request.target)
                if check.tree_hash and check.tree_hash != digest:
                    raise Refused("unexpected installed content")
                receipt = replace(receipt, tree_hash=digest)
                writer.verify(receipt)
            except Exception:
                self._failure(receipt, writer, item, pending)
                raise
            item["tree_hash"] = digest
            item["files"] = {(request.target / f).relative_to(request.project).as_posix(): h for f, h in hashes.items()}
            if record_pin:
                try:
                    state.record_pin(request, original)
                except (OSError, Refused):
                    warnings = (*tuple(warnings or ()), "pin_unverified")
                else:
                    if not recovery.pin_matches(request):
                        warnings = (*tuple(warnings or ()), "pin_unverified")
            self._finish(receipt, item, pending, warnings)
            return receipt

    def _require_idle(self, request):
        if recovery.journal(self.home, request).exists():
            raise Refused("pending operation, inspect before reconciling")

    def _finish(self, receipt, item, pending, warnings):
        self.last_warnings = tuple(warnings or ())
        if self.last_warnings:
            item["warnings"] = list(self.last_warnings)
            logging.getLogger(__name__).warning("Committed %s with warnings %s", item["id"], self.last_warnings)
        recovery.finish(self.home, receipt, item, pending)

    def _failure(self, receipt, provider, item, pending):
        request = receipt.request
        paths = [request.target]
        if "backup" in item:
            paths.append(request.project / item["backup"])
        if pending:
            try:
                if item["event"] == "install":
                    provider.verify_absent(request)
                else:
                    provider.verify(receipt)
            except (OSError, Refused):
                return  # The outcome is uncertain. Retain the approved operation for inspection.
            if len(paths) > 1 and (not request.target.is_dir() or paths[1].exists()):
                return
            recovery.clear(*pending)
        left = [p.relative_to(request.project).as_posix() for p in paths if p.exists()]
        state.append(request, self.home, state.event(receipt, provider, "failed", uuid4().hex,
                                                   operation_id=item["id"], left=left))

    def reconcile(self, request: Request, *, approve: Callable[[dict], bool]) -> dict:
        """Complete the histories for an interrupted Guard commit after fresh verification."""
        self._settings(request)
        self.last_warnings = ()
        result = recovery.reconcile(self.home, request, self._provider("skill_guard", "verify"), approve)
        warnings = list(result.get("warnings", []))
        if result.get("pin_unverified") and "pin_unverified" not in warnings:
            warnings.append("pin_unverified")
        self.last_warnings = tuple(warnings)
        return result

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
        self.last_warnings = ()
        request = receipt.request
        config = self._settings(request)
        self._require_idle(request)
        provider = self._provider(receipt.lifecycle, "uninstall")
        state.require_active(receipt, provider, self.home)
        approved_lock = provider.verify(receipt)
        original = state.manifest(request)
        if not request.target.exists():
            raise Refused("missing target, review the lock before using forget_missing")
        digest, _ = state.snapshot(request.target)
        tx = uuid4().hex
        backup = state.safe(request.project / ".skilleto/backups" / f"{tx}-{request.skill.name}")
        removal = Removal(receipt, digest, backup, approved_lock)
        if approve(deepcopy(removal)) is not True:
            raise Refused("removal not approved")
        with self._operation(request, receipt.lifecycle):
            self._require_idle(request)
            if (self._settings(request) != config or state.snapshot(request.target)[0] != digest
                    or state.safe(backup).exists()):
                raise Refused("removal plan changed")
            state.require_active(receipt, provider, self.home)
            if provider.verify(receipt) != approved_lock or state.manifest(request) != original:
                raise Refused("lock or manifest changed")
            item = state.event(receipt, provider, "uninstall", tx, install_id=receipt.install_id,
                               archived_hash=digest, backup=backup.relative_to(request.project).as_posix())
            pending = recovery.begin(self.home, receipt, item)
            try:
                warnings = provider.uninstall(removal)
                if state.safe(request.target).exists() or state.snapshot(backup)[0] != digest:
                    raise Refused("removal or backup verification failed")
            except Exception:
                self._failure(receipt, provider, item, pending)
                raise
            self._finish(receipt, item, pending, warnings)
            return backup

    def forget_missing(self, receipt: Receipt, *, approve: Callable[[MissingEntry], bool]) -> None:
        """Close a verified record for an absent directory. Never remove files or a pin."""
        self.last_warnings = ()
        request = receipt.request
        config = self._settings(request)
        self._require_idle(request)
        provider = self._provider(receipt.lifecycle, "forget_missing")
        state.require_active(receipt, provider, self.home)
        if request.target.exists():
            raise Refused("target still present")
        tx = uuid4().hex
        plan = MissingEntry(receipt, tx, provider.verify(receipt))
        if approve(deepcopy(plan)) is not True:
            raise Refused("forget not approved")
        with self._operation(request, receipt.lifecycle):
            self._require_idle(request)
            state.require_active(receipt, provider, self.home)
            if self._settings(request) != config or request.target.exists() or provider.verify(receipt) != plan.approved_lock:
                raise Refused("missing entry plan changed")
            item = state.event(receipt, provider, "forget", tx, install_id=receipt.install_id)
            pending = recovery.begin(self.home, receipt, item)
            try:
                warnings = provider.forget_missing(plan)
                provider.verify_absent(request)
            except Exception:
                self._failure(receipt, provider, item, pending)
                raise
            self._finish(receipt, item, pending, warnings)
