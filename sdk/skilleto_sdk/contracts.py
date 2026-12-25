"""Provider API v1. All providers are trusted code selected by the embedding host."""

from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
import re
from typing import Protocol

API_VERSION = 1


class Refused(ValueError):
    """The operation cannot be verified or was not approved."""


class Verdict(IntEnum):
    PASS = 0
    REVIEW = 1
    BLOCK = 2


def segment(value: str) -> bool:
    return (isinstance(value, str) and bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", value))
            and not value.endswith(".") and not re.fullmatch(
                r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", value))


@dataclass(frozen=True)
class Candidate:
    source: str
    revision: str
    path: str
    name: str

    def __post_init__(self):
        if not all(isinstance(s, str) for s in (self.source, self.path, self.revision, self.name)):
            raise Refused("candidate identifiers must be strings")
        if (self.source.count("/") != 1 or not all(map(segment, self.source.split("/")))
                or not re.fullmatch("[0-9a-f]{40}", self.revision)
                or (self.path != "." and not all(map(segment, self.path.split("/"))))
                or not segment(self.name) or self.name.lower() == "skilleto"):
            raise Refused("invalid project skill pin")

    def pin(self):
        return {"source": self.source, "revision": self.revision, "path": self.path}


@dataclass(frozen=True)
class HostAdapter:
    id: str
    directory: str

    def __post_init__(self):
        if not segment(self.id) or not self.directory.startswith(".") or not segment(self.directory[1:]):
            raise Refused("invalid host")


CODEX = HostAdapter("codex", ".agents")
CLAUDE = HostAdapter("claude-code", ".claude")


@dataclass(frozen=True)
class Request:
    project: Path
    host: HostAdapter
    skill: Candidate

    @property
    def target(self):
        return self.project / self.host.directory / "skills" / self.skill.name


@dataclass(frozen=True)
class Evidence:
    verdict: Verdict
    findings: tuple[str, ...] = ()
    tree_hash: str = ""
    token: str = field(default="", repr=False)
    scanners: tuple[str, ...] = ()
    findings_digest: str = ""


@dataclass(frozen=True)
class Proposal:
    request: Request
    security: str
    lifecycle: str
    recovery: str
    evidence: Evidence
    verdict: Verdict
    audits: tuple[str, ...]
    record_pin: bool
    install_id: str


@dataclass(frozen=True)
class Receipt:
    request: Request
    lifecycle: str
    recovery: str
    tree_hash: str
    install_id: str
    installer_version: str
    scanners: tuple[str, ...]
    gate_verdict: str | None = None


@dataclass(frozen=True)
class Removal:
    receipt: Receipt
    current_hash: str
    backup: Path
    approved_lock: object = None


@dataclass(frozen=True)
class MissingEntry:
    receipt: Receipt
    operation_id: str
    approved_lock: object


class Provider(Protocol):
    id: str
    api_version: int


class RegistryProvider(Provider, Protocol):
    def search(self, query: str) -> list[Candidate]: ...


class AuditProvider(Provider, Protocol):
    def audit(self, candidate: Candidate) -> Evidence: ...


class ScannerProvider(Provider, Protocol):
    def scan(self, request: Request) -> Evidence: ...


class SecurityProvider(Provider, Protocol):
    def check(self, request: Request) -> Evidence: ...


class LifecycleProvider(Provider, Protocol):
    version: str
    def lock(self, request: Request) -> tuple[str, str]: ...
    def install(self, proposal: Proposal) -> tuple[str, ...] | None: ...
    def verify(self, receipt: Receipt) -> object: ...
    def uninstall(self, removal: Removal) -> tuple[str, ...] | None: ...
