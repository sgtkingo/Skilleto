"""Skilleto-owned state. A provider never receives a manifest or history write API."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
from tempfile import NamedTemporaryFile

from .config import parse, read_object
from .contracts import Candidate, Receipt, Refused, segment


def safe(path: Path):
    if (path.resolve() != path or path.is_symlink() or
            (path.exists() and not path.is_dir() and
             (not path.is_file() or path.stat().st_nlink != 1))):
        raise Refused(f"unsafe path: {path}")
    return path


def snapshot(folder: Path):
    """Guard v1 tree format for plain files only. Fail on incomplete traversal."""
    hashes = {}

    def visit(directory):
        for path in safe(directory).iterdir():
            mode = safe(path).lstat().st_mode
            if stat.S_ISDIR(mode):
                visit(path)
            elif stat.S_ISREG(mode):
                with path.open("rb") as stream:
                    digest = sha256()
                    for block in iter(lambda: stream.read(65536), b""):
                        digest.update(block)
                hashes[path.relative_to(folder).as_posix()] = digest.hexdigest()
            else:
                raise Refused("special file in skill")
    visit(folder)
    if "SKILL.md" not in hashes:
        raise Refused("missing SKILL.md")
    tree = sha256()
    for path, digest in sorted(hashes.items()):
        tree.update(f"file\0{path}\0{digest}\n".encode())
    return tree.hexdigest(), hashes


def manifest(request):
    path = safe(request.project / ".skilleto/skills.json")
    data = read_object(path, {"v": 1, "skills": {}})
    if (set(data) != {"v", "skills"} or type(data["v"]) is not int or data["v"] != 1
            or not isinstance(data["skills"], dict)):
        raise Refused("invalid project manifest")
    names = set()
    for name, pin in data["skills"].items():
        if (name.lower() in names or not isinstance(pin, dict)
                or set(pin) != {"source", "revision", "path"}):
            raise Refused("ambiguous project pin")
        names.add(name.lower())
        candidate = Candidate(name=name, **pin)
        if name.lower() == request.skill.name.lower() and candidate != request.skill:
            raise Refused("project pin conflict")
    return data


def record_pin(request, original):
    if request.skill.name in original["skills"]:
        return
    path = safe(request.project / ".skilleto/skills.json")
    path.parent.mkdir(exist_ok=True)
    data = {"v": 1, "skills": {**original["skills"], request.skill.name: request.skill.pin()}}
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        tmp.write(json.dumps(data, indent=2).encode() + b"\n")
    try:
        if manifest(request) != original:
            raise Refused("manifest changed during install")
        os.replace(staged, path)
        if manifest(request) != data:
            raise Refused("manifest verification failed")
    finally:
        staged.unlink(missing_ok=True)


def event(receipt, provider, action, event_id, **extra):
    r = receipt.request
    file, key = provider.lock(r)
    return dict(v=1, id=event_id, ts=datetime.now(timezone.utc).isoformat(), event=action,
                project=str(r.project), scope="project", host=r.host.id, skill=r.skill.name,
                source=r.skill.source, revision=r.skill.revision, skill_path=r.skill.path,
                paths=[dict(type="dir", path=r.target.relative_to(r.project).as_posix())],
                installer=getattr(provider, "installer", provider.id), installer_version=receipt.installer_version,
                scanners=list(receipt.scanners), gate_verdict=receipt.gate_verdict,
                lifecycle_provider=receipt.lifecycle, recovery=receipt.recovery, tree_hash=receipt.tree_hash,
                lock={"file": file, "key": key}, **extra)


def histories(request, home):
    return [request.project / ".skilleto/history.jsonl", home / "history.jsonl"]


def append(request, home, item, *, paths=None):
    errors = []
    for path in histories(request, home) if paths is None else paths:
        try:
            safe(path).parent.mkdir(exist_ok=True)
            with safe(path).open("a+b") as out:
                separator = b""
                if out.seek(0, os.SEEK_END):
                    out.seek(-1, os.SEEK_END)
                    if out.read(1) != b"\n":
                        separator = b"\n"
                out.write(separator + json.dumps(item, separators=(",", ":")).encode() + b"\n")
                out.flush()
                os.fsync(out.fileno())
        except (OSError, Refused) as exc:
            errors.append(str(exc))
    if errors:
        raise Refused("disk changed, history incomplete: " + ", ".join(errors))


def _record(request, home, *, replay=None):
    results = []
    missing = []
    for path in histories(request, home):
        records = {}
        seen = False
        if not safe(path).exists():
            results.append(None)
            missing.append(path)
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            item = parse(line)
            if not isinstance(item, dict):
                raise Refused("invalid install history")
            if replay is not None and item.get("id") == replay["id"]:
                if seen or item != replay:
                    raise Refused("conflicting history event")
                seen = True
                continue
            if (item.get("project") != str(request.project) or item.get("host") != request.host.id
                    or item.get("skill") != request.skill.name):
                continue
            if item.get("event") == "install":
                key = item.get("id")
                if not isinstance(key, str) or key in records:
                    raise Refused("invalid or duplicate install ID")
                records[key] = item
            elif item.get("event") in ("uninstall", "forget"):
                key = item.get("install_id")
                if not isinstance(key, str) or key not in records:
                    raise Refused("unmatched removal")
                del records[key]
        if len(records) > 1:
            raise Refused("ambiguous install history")
        if not seen:
            missing.append(path)
        results.append(next(iter(records.values()), None))
    if results[0] != results[1]:
        raise Refused("install histories disagree")
    return results[0], missing


def receipt_from_record(request, item):
    install_id = item.get("install_id", item.get("id"))
    if (not segment(item.get("lifecycle_provider")) or item.get("recovery") not in ("atomic", "backup")
            or not isinstance(install_id, str) or not re.fullmatch("[0-9a-f]{32}", install_id)
            or not isinstance(item.get("installer_version"), str) or not item["installer_version"]
            or not isinstance(item.get("scanners"), list) or not all(isinstance(s, str) for s in item["scanners"])
            or not isinstance(item.get("tree_hash"), str) or not re.fullmatch("[0-9a-f]{64}", item["tree_hash"])):
        raise Refused("not an SDK install record")
    return Receipt(request, item["lifecycle_provider"], item["recovery"], item["tree_hash"], install_id,
                   item["installer_version"], tuple(item["scanners"]), item.get("gate_verdict"))


def active(request, home):
    item, _ = _record(request, home)
    if item is None:
        return None
    return receipt_from_record(request, item)


def matches_event(item, receipt, provider, action, tx):
    """Compare original records without rewriting append-only preview histories."""
    expected = event(receipt, provider, action, tx)
    del expected["ts"]
    request = receipt.request
    if (provider.id == "skill_guard" and request.host.id == "claude-code"
            and receipt.installer_version in ("0.1.3+skilleto.1", "0.1.3+skilleto.2")
            and item.get("lock") == {"file": "skill-gate.lock.json", "key": request.skill.name}):
        expected["lock"]["key"] = request.skill.name
    return all(item.get(k) == v for k, v in expected.items())


def require_active(receipt: Receipt, provider, home, *, replay=None):
    """Do not infer ownership from a lock, or from the current provider preference."""
    item, missing = _record(receipt.request, home, replay=replay)
    if item is None or not matches_event(item, receipt, provider, "install", receipt.install_id):
        raise Refused("install record mismatch")
    return missing
