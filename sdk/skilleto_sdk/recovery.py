"""Private Guard operation journal. Reconciliation never repeats a provider write."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from . import state
from .config import read_object
from .contracts import Refused


def journal(home: Path, request):
    identity = [os.path.normcase(str(request.project)), request.host.id, request.skill.name.lower()]
    key = sha256(json.dumps(identity).encode()).hexdigest()
    return state.safe(home / "pending" / f"{key}.json")


@contextmanager
def exclusive(home, request):
    """Use a stable inode across replacement and removal of the adjacent intent file."""
    path = journal(home, request).with_suffix(".lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    with state.safe(path).open("a+b") as stream:
        try:
            stream.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise Refused("another operation is active") from exc
        if not os.path.samestat(os.fstat(stream.fileno()), state.safe(path).stat()):
            raise Refused("operation lock changed")
        yield


def _save(path, item, previous):
    with NamedTemporaryFile(dir=path.parent, delete=False) as out:
        staged = Path(out.name)
        try:
            out.write(json.dumps(item, separators=(",", ":")).encode())
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            out.close()
            staged.unlink(missing_ok=True)
            raise
    try:
        if read_object(state.safe(path), None) != previous:
            raise Refused("pending operation changed")
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def begin(home, receipt, item):
    if receipt.lifecycle != "skill_guard":
        return None
    path = journal(home, receipt.request)
    _save(path, item, None)
    return path, deepcopy(item)


def clear(path, expected):
    if read_object(state.safe(path), None) != expected:
        raise Refused("pending operation changed")
    path.unlink()


def finish(home, receipt, item, pending):
    if not pending:
        state.append(receipt.request, home, item)
        return
    path, original = pending
    _save(path, item, original)
    prior, missing = state._record(receipt.request, home, replay=item)
    if item["event"] == "install":
        if prior is not None:
            raise Refused("another installation is active")
    elif prior is None or prior.get("id") != receipt.install_id:
        raise Refused("original installation changed")
    if len(missing) == 2:
        state.append(receipt.request, home, item)
    elif missing:
        state.append(receipt.request, home, item, paths=missing)
    clear(path, item)


def pin_matches(request):
    try:
        return state.manifest(request)["skills"].get(request.skill.name) == request.skill.pin()
    except (OSError, Refused):
        return False


def _inspect(home, request, provider):
    original = read_object(journal(home, request), None)
    if original is None:
        raise Refused("no pending operation")
    item = deepcopy(original)
    receipt = state.receipt_from_record(request, item)
    action, tx = item.get("event"), item.get("id")
    if (action not in ("install", "uninstall", "forget") or not isinstance(tx, str)
            or not re.fullmatch("[0-9a-f]{32}", tx) or receipt.lifecycle != provider.id):
        raise Refused("unexpected pending operation")
    expected = state.event(receipt, provider, action, tx)
    del expected["ts"]
    if any(item.get(k) != v for k, v in expected.items()):
        raise Refused("pending operation does not match the request")

    resolution = "complete_history"
    observed = {}
    present = state.safe(request.target).exists()
    if action == "install":
        if tx != receipt.install_id:
            raise Refused("pending install ID mismatch")
        if not present:
            provider.verify_absent(request)
            resolution = "abandon_uncommitted"
        else:
            provider.verify(receipt)
            digest, hashes = state.snapshot(request.target)
            observed["current_hash"] = digest
            if digest == receipt.tree_hash:
                item.setdefault("files", {(request.target / f).relative_to(request.project).as_posix(): h
                                          for f, h in hashes.items()})
            else:
                observed["modified"] = True
                item.setdefault("files", {})  # never claim user edits as installed files
            if item.get("record_pin") and not pin_matches(request):
                observed["pin_unverified"] = True
                if "files" not in original:
                    item.setdefault("warnings", []).append("pin_unverified")
        prior, missing = state._record(request, home, replay=item)
        if prior is not None:
            raise Refused("another installation is active")
    else:
        if action == "uninstall":
            backup = state.safe(request.project / ".skilleto/backups" / f"{tx}-{request.skill.name}")
            if item.get("backup") != backup.relative_to(request.project).as_posix():
                raise Refused("unexpected archive path")
            if present and not backup.exists():
                provider.verify(receipt)
                if state.snapshot(request.target)[0] != item.get("archived_hash"):
                    raise Refused("target changed before removal")
                resolution = "abandon_uncommitted"
            elif present or not backup.is_dir() or state.snapshot(backup)[0] != item.get("archived_hash"):
                raise Refused("archive does not match pending removal")
        elif present:
            raise Refused("target exists during forget")
        if not present:
            try:
                provider.verify_absent(request)
            except Refused:
                provider.verify(receipt)  # require the original, complete lock entry
                if action == "forget":
                    resolution = "abandon_uncommitted"
                else:
                    resolution = "archive_only"
                    item.update(event="failed", operation="uninstall", left=[item["backup"]])
        missing = state.require_active(receipt, provider, home, replay=item)
    if resolution == "abandon_uncommitted" and len(missing) != 2:
        raise Refused("history already contains this operation")
    return original, item, missing, dict(item, resolution=resolution, **observed)


def reconcile(home, request, provider, approve):
    with exclusive(home, request):
        evidence = _inspect(home, request, provider)
        original, item, missing, plan = evidence
        if approve(deepcopy(plan)) is not True:
            raise Refused("history reconciliation not approved")
        if _inspect(home, request, provider) != evidence:
            raise Refused("reconciliation evidence changed during approval")
        path = journal(home, request)
        if item["event"] == "install" and item != original:
            # Freeze derived file evidence before the first append, even if recovery itself is interrupted.
            _save(path, item, original)
            original = item
        if plan["resolution"] != "abandon_uncommitted" and missing:
            state.append(request, home, item, paths=missing)
        clear(path, original)
        return plan
