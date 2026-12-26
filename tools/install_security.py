"""Install pinned security tools and select Guard when requested. Leave hooks unchanged."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile


GUARD = ("MilJav11/skilleto-guard", "2b3422c78b3b2f088d8a5184fd9a0695f995b4fa")
SCANNER = ("NVIDIA/SkillSpector", "9af01233e8f77a83c230829787e243e56d5c24e7")
VERSION = "2.13.9"
POSIX = os.name == "posix"


def run(*command, cwd):
    # Do not let project Git settings, hooks or an active environment redirect setup.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "UV_", "PYTHON")) and k != "VIRTUAL_ENV"}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    return subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, text=True, check=True).stdout.strip()


def checkout(source, folder):
    repo, commit = source
    run("git", "init", "--quiet", "--template=", cwd=folder)
    run("git", "remote", "add", "origin", f"https://github.com/{repo}.git", cwd=folder)
    run("git", "fetch", "--quiet", "--depth=1", "--no-tags", "origin", commit, cwd=folder)
    if run("git", "rev-parse", "FETCH_HEAD", cwd=folder) != commit:
        raise ValueError(f"{repo}: unexpected commit")
    run("git", "checkout", "--quiet", "--detach", commit, cwd=folder)


def install_gate(source, runtime):
    # Match the upstream managed file layout and manifest. Leave out radar,
    # the second judgment skill, tests and project-specific settings.
    files = [source / "bin/skill-gate", source / "policy/default.json", source / "LICENSE"]
    files.extend((source / "skill_gate").glob("*.py"))
    lines = []
    for path in files:
        name = path.relative_to(source)
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"unexpected Guard source: {name}")
        target = runtime / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(path, target)
        target.chmod(0o755 if name.as_posix() == "bin/skill-gate" else 0o644)
        lines.append(f"{hashlib.sha256(target.read_bytes()).hexdigest()}  {name.as_posix()}\n")
    (runtime / ".skill-gate-sha256").write_text("".join(sorted(lines)), encoding="utf-8")
    run(runtime / "bin/skill-gate", "--help", cwd=runtime)


def remove_readonly(function, name, error):
    # Git object files on Windows are read-only, even in a fresh checkout.
    if os.name == "nt" and function is os.unlink and isinstance(error, PermissionError):
        os.chmod(name, stat.S_IWRITE)
        function(name)
    else:
        raise error


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate key in Skilleto config")
    return fields


def config_bytes(path):
    if (not path.is_absolute() or path.is_symlink() or path.resolve() != path
            or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1))):
        raise ValueError(f"unsafe Skilleto config path: {path}")
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def guard_config(original):
    # This checksum-pinned helper runs in isolation without importing the SDK.
    cfg = json.loads(original.decode("utf-8"), object_pairs_hook=unique_fields) if original is not None else {"v": 2}
    if not isinstance(cfg, dict) or type(cfg.get("v")) is not int:
        raise ValueError("invalid Skilleto config")
    if cfg["v"] == 1:
        if (cfg.keys() - {"v", "skill_gate", "skillspector", "audit_fail"}
                or cfg.get("skill_gate", "off") not in ("off", "prefer", "require")):
            raise ValueError("invalid legacy Skilleto config")
        cfg = {"v": 2, "security": {"checks": {"skillspector": cfg.get("skillspector", False)},
                                    "audit_fail": cfg.get("audit_fail", "block")}}
    if cfg["v"] != 2 or cfg.keys() - {"v", "security", "lifecycle"}:
        raise ValueError("unsupported Skilleto config")
    security = cfg.setdefault("security", {})
    life = cfg.get("lifecycle", {})
    if (not isinstance(security, dict) or security.keys() - {"provider", "checks", "audit_fail"}
            or security.get("provider", "passive_local") not in ("passive_local", "skill_guard")
            or security.get("audit_fail", "block") not in ("block", "review")
            or not isinstance(life, dict) or life.keys() - {"provider", "recovery"}
            or life.get("provider", "auto") not in ("auto", "native", "skill_guard")
            or life.get("recovery", "backup") not in ("backup", "atomic")):
        raise ValueError("unsupported Skilleto security or lifecycle settings")
    checks = security.get("checks", {})
    if (not isinstance(checks, dict) or checks.keys() - {"registry_audits", "skillspector"}
            or any(type(value) is not bool for value in checks.values())):
        raise ValueError("invalid Skilleto security checks")
    if life.get("provider") == "native":
        life["provider"] = "auto"
        print("skilleto: Guard requires lifecycle.provider = auto instead of native")
    elif security.get("provider") == "skill_guard":
        return original
    security["provider"] = "skill_guard"
    return (json.dumps(cfg, indent=2) + "\n").encode()


def activate_guard(path, original, updated):
    if config_bytes(path) != original:
        raise ValueError("Skilleto config changed during setup")
    if original == updated:
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    staged = Path(stream.name)
    try:
        with stream:
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        if config_bytes(path) != original:
            raise ValueError("Skilleto config changed during setup")
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def install(home, guard, check):
    if guard and not POSIX:
        raise ValueError("Guard 0.1.3 needs Linux, macOS or WSL. Use standalone SkillSpector on Windows.")
    home = home.resolve(strict=True)
    bin_dir = home / ".local/bin"
    data = home / ".local/share"
    scanner = data / "skilleto" / f"skillspector-{VERSION}"
    runtime = Path(os.environ.get("XDG_DATA_HOME") or data) / "skill-gate"
    targets = [scanner]
    links = {}
    if POSIX:
        links[bin_dir / "skillspector"] = scanner / ".venv/bin/skillspector"
    if guard:
        config = Path(os.environ.get("SKILLETO_HOME") or home / ".skilleto") / "config.json"
        original = config_bytes(config)
        updated = guard_config(original)
        print(f"skilleto: Guard setup selects security.provider = skill_guard in {config}", flush=True)
        targets.append(runtime)
        links[bin_dir / "skill-gate"] = runtime / "bin/skill-gate"
    for path in [*targets, *links]:
        if not path.is_absolute() or path.parent.resolve() != path.parent or not path.is_relative_to(home):
            raise ValueError(f"unsafe or redirected security tool path: {path}")
        if check and (path.is_symlink() or path.exists()):
            print(f"skilleto: {path} already present (contents not verified)")
            continue
        if path.is_symlink() or path.exists() or path.resolve() != path:
            raise ValueError(f"{path} exists. Keep existing tools and run without the setup switch.")
        print(f"skilleto: security setup target {path}", flush=True)
    if check:
        return
    for tool in ["git", "uv"] + (["python3.12"] if guard else []):
        if not shutil.which(tool):
            raise ValueError(f"{tool} is required for security setup")

    created, linked = [], []
    try:
        for folder in targets:
            folder.mkdir(parents=True, mode=0o700)
            created.append((folder, folder.stat()))
        if guard:
            with tempfile.TemporaryDirectory() as temp:
                source = Path(temp).resolve()
                checkout(GUARD, source)
                install_gate(source, runtime)
        checkout(SCANNER, scanner)
        run("uv", "sync", "--frozen", "--no-dev", "--no-config", "--no-python-downloads",
            "--python", sys.executable, cwd=scanner)
        exe = scanner / (".venv/bin/skillspector" if POSIX else ".venv/Scripts/skillspector.exe")
        if run(exe, "--version", cwd=scanner) != f"SkillSpector v{VERSION}":
            raise ValueError("unexpected SkillSpector version")
        if links:
            bin_dir.mkdir(parents=True, exist_ok=True)
        for path, target in links.items():
            path.symlink_to(target)
            linked.append(path)
        if guard:
            activate_guard(config, original, updated)
    except BaseException:
        for path in linked:
            if path.is_symlink() and path.readlink() == links[path]:
                path.unlink()
        for folder, original in reversed(created):
            if (folder.exists() and folder.resolve() == folder and folder.is_relative_to(home)
                    and os.path.samestat(original, folder.stat())):
                shutil.rmtree(folder, onexc=remove_readonly)
        raise
    print(f"skilleto: installed SkillSpector {VERSION} at {exe}")
    if guard:
        print(f"skilleto: installed skill-gate 0.1.3 at {bin_dir / 'skill-gate'}")
    if links:
        print(f"skilleto: ensure {bin_dir} is on PATH in the agent session.")
    if guard:
        print(f"skilleto: skill_guard enabled in {config}. Hooks unchanged.")
    else:
        print("skilleto: hooks and user policy unchanged. Configure security.checks.skillspector = true "
              "in your Skilleto v2 config to opt in.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", choices=("guard", "skillspector"))
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    try:
        if sys.version_info < (3, 12):
            raise ValueError("Python 3.12 or newer is required for security setup")
        install(Path.home(), options.module == "guard", options.check)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"skilleto: security setup stopped: {error}")
