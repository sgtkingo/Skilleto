"""Install optional, pinned security tools for the current user. No hooks or policy edits."""

import argparse
import hashlib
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
    print("skilleto: hooks and user policy unchanged. Configure " +
          ('security.provider = "skill_guard"' if guard else 'security.checks.skillspector = true')
          + " in your Skilleto v2 config to opt in.")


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
