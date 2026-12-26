"""Configuration is data only. Installations and imports are never driven by a file."""
import json
from dataclasses import dataclass
from pathlib import Path

from .contracts import Refused, segment


def parse(text):
    def unique(items):
        data = dict(items)
        if len(data) != len(items):
            raise Refused("duplicate JSON key")
        return data

    try:
        return json.loads(text, object_pairs_hook=unique)
    except ValueError as exc:
        raise Refused(f"invalid JSON: {exc}") from exc


def fields(obj, *names):
    if not isinstance(obj, dict) or obj.keys() - set(names):
        raise Refused(f"expected only fields {names}")
    return obj


def switch(data, name, default):
    value = data.get(name, default)
    if type(value) is not bool:
        raise Refused(f"{name} must be a boolean")
    return value


def read_object(path, default):
    if (path.resolve() != path or path.is_symlink() or
            (path.exists() and (not path.is_file() or path.stat().st_nlink != 1))):
        raise Refused(f"unexpected link: {path}")
    try:
        result = parse(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    if not isinstance(result, dict):
        raise Refused(f"expected object in {path}")
    return result


@dataclass(frozen=True)
class Registry:
    id: str
    discovery: bool = True
    audits: bool = True
    priority: int = 100


@dataclass(frozen=True)
class Settings:
    security: str = "passive_local"
    registry_audits: bool = True
    skillspector: bool = False
    audit_fail: str = "block"
    lifecycle: str = "auto"
    recovery: str = "backup"
    registries: tuple[Registry, ...] = (Registry("skills_sh"),)

    @classmethod
    def load(cls, home: Path):
        cfg = read_object(home / "config.json", {"v": 2})
        reg = read_object(home / "registries.json", {"v": 1, "registries": {"skills_sh": {}}})
        if type(cfg.get("v")) is not int or type(reg.get("v")) is not int or reg["v"] != 1:
            raise Refused("invalid config version")
        if cfg["v"] == 1:
            fields(cfg, "v", "audit_fail", "skillspector", "skill_gate")
            # Ambiguous opt-in must never silently turn off a previously selected gate.
            gate = cfg.get("skill_gate", "off")
            if gate not in ("off", "prefer", "require"):
                raise Refused("invalid legacy skill_gate setting")
            cfg = {"v": 2, "security": {
                "provider": "passive_local" if gate == "off" else "skill_guard",
                "checks": {"skillspector": switch(cfg, "skillspector", False)},
                "audit_fail": cfg.get("audit_fail", "block")}}
        if cfg["v"] != 2:
            raise Refused("unsupported config version")
        fields(cfg, "v", "security", "lifecycle")
        sec = fields(cfg.get("security", {}), "provider", "checks", "audit_fail")
        checks = fields(sec.get("checks", {}), "registry_audits", "skillspector")
        life = fields(cfg.get("lifecycle", {}), "provider", "recovery")
        security, lifecycle = sec.get("provider", "passive_local"), life.get("provider", "auto")
        audit_fail, recovery = sec.get("audit_fail", "block"), life.get("recovery", "backup")
        if not (segment(security) and segment(lifecycle) and audit_fail in ("block", "review")
                and recovery in ("backup", "atomic")):
            raise Refused("invalid provider, audit_fail or recovery")
        fields(reg, "v", "registries")
        if not isinstance(reg.get("registries"), dict):
            raise Refused("missing registry map")
        active = []
        for name, options in reg["registries"].items():
            fields(options, "enabled", "discovery", "audits", "priority")
            priority = options.get("priority", 100)
            if not segment(name) or type(priority) is not int:
                raise Refused("invalid registry name or priority")
            entry = Registry(name, switch(options, "discovery", True), switch(options, "audits", True), priority)
            if switch(options, "enabled", True):
                active.append(entry)
        active.sort(key=lambda r: (-r.priority, r.id))
        return cls(security, switch(checks, "registry_audits", True), switch(checks, "skillspector", False),
                   audit_fail, lifecycle, recovery, tuple(active))
