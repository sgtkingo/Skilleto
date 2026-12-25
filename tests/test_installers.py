"""Offline scope checks using a disposable home and a local source tree."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SHELL = shutil.which("sh")
if os.name == "nt":
    # Git Bash supplies the POSIX find, sort and checksum tools on Windows.
    SHELL = shutil.which("sh", path=str(Path(os.environ["ProgramFiles"]) / "Git/bin")) or SHELL
POWERSHELL = shutil.which("pwsh") or shutil.which("powershell")


class InstallerTests(unittest.TestCase):
    def check_scopes(self, command):
        with tempfile.TemporaryDirectory(prefix="skilleto test ") as temp:
            home, first, second = (Path(temp) / name for name in ("home", "first", "second"))
            for directory in (home, first, second):
                directory.mkdir()
            existing = first / ".agents/skills/existing/SKILL.md"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(b"keep")
            env = {k: v for k, v in os.environ.items() if not k.startswith("SKILLETO_")}
            env.update(HOME=str(home), INSTALLER_ROOT=ROOT.as_posix(),
                       SKILLETO_SOURCE=ROOT.as_posix(), SKILLETO_HOST="both")

            def run(project, **options):
                result = subprocess.run(command, cwd=project, env={**env, **options},
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
                output = result.stdout.decode(errors="replace")
                self.assertEqual(result.returncode, 0, output)
                scope = options.get("SKILLETO_SCOPE", "global")
                self.assertIn(f"{scope} scope for Skilleto", output)
                self.assertIn("Skills it installs stay in the active project only", output)

            # Start with a smaller local distribution to exercise a real update.
            previous = Path(temp) / "previous"
            previous.mkdir()
            (previous / "SKILL.md").write_text('---\nname: skilleto\nmetadata:\n  version: "0.1.0"\n---\n')
            run(first, SKILLETO_SOURCE=previous.as_posix())
            self.assertEqual(list(first.rglob("SKILL.md")), [existing])
            self.assertTrue((home / ".agents/skills/skilleto/SKILL.md").is_file())
            self.assertFalse(any(second.iterdir()))
            run(second, SKILLETO_SCOPE="project")
            run(first, SKILLETO_UPDATE="1")
            self.assertEqual(existing.read_bytes(), b"keep")
            self.assertEqual(list(first.rglob("SKILL.md")), [existing])
            for base in (home, second):
                self.assertFalse((base / ".skilleto/skills.json").exists())
                for host in (".claude", ".agents"):
                    installed = base / host / "skills/skilleto"
                    source = ROOT / "skills/skilleto"
                    for file in source.rglob("*.md"):
                        self.assertEqual((installed / file.relative_to(source)).read_bytes(), file.read_bytes())

    @unittest.skipUnless(SHELL, "POSIX shell unavailable")
    def test_shell(self):
        self.check_scopes([SHELL, "-c", 'HOME="$(cd ../home && pwd)" && export HOME && . "$INSTALLER_ROOT/install.sh"'])

    @unittest.skipUnless(POWERSHELL, "PowerShell unavailable")
    def test_powershell(self):
        self.check_scopes([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", """
            $ErrorActionPreference = 'Stop'
            Set-Variable -Name HOME -Value $env:HOME -Force
            if ($HOME -ne (Resolve-Path ../home).Path) { throw 'Expected temporary home' }
            # Exercise the documented pipeline with the local installer as input.
            Get-Content -Raw -LiteralPath (Join-Path $env:INSTALLER_ROOT 'install.ps1') | Invoke-Expression
        """])

    def security_options(self, command, option, guard_option):
        with tempfile.TemporaryDirectory(prefix="security option ") as temp:
            home = Path(temp).resolve() / "home"
            home.mkdir()
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith("SKILLETO_") and k != "XDG_DATA_HOME"}
            env.update(HOME=str(home), USERPROFILE=str(home), TEST_PYTHON=Path(sys.executable).as_posix(),
                       SKILLETO_SOURCE=ROOT.as_posix(),
                       INSTALLER_ROOT=ROOT.as_posix(), SKILLETO_UPDATE="check")

            def run(args, success, message, **options):
                result = subprocess.run([*command, *args], env={**env, **options}, cwd=temp,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
                output = result.stdout.decode(errors="replace")
                self.assertEqual(result.returncode == 0, success, output)
                self.assertIn(message, output)
                # PowerShell can initialize AppData/Roaming on startup.
                for folder in (".local", ".claude", ".agents", ".skilleto"):
                    self.assertFalse((home / folder).exists(), output)

            run([option], True, "security setup target")
            run([guard_option], os.name != "nt", "WSL" if os.name == "nt" else "skill-gate")
            run([], False, "user-wide", SKILLETO_SCOPE="project", SKILLETO_SECURITY="guard")
            run([], False, "SKILLETO_SECURITY", SKILLETO_SECURITY="optional")
            # A different checkout cannot inject a setup script, even during --check.
            fake = Path(temp) / "fake"
            shutil.copytree(ROOT / "skills/skilleto", fake / "skills/skilleto")
            (fake / "tools").mkdir()
            (fake / "tools/install_security.py").write_text("raise RuntimeError('unexpected execution')")
            run([], False, "checksum mismatch", SKILLETO_SECURITY="skillspector", SKILLETO_SOURCE=fake.as_posix())

    @unittest.skipUnless(SHELL and sys.version_info >= (3, 12), "needs shell and Python 3.12+")
    def test_shell_security_options(self):
        # Use the test interpreter under the launcher's expected name. Exercise
        # POSIX argument handling on Git Bash, the helper still sees real Windows.
        self.security_options([SHELL, "-c", """
            HOME="$(cd home && pwd)" && export HOME
            mkdir -p bin
            printf '%s\\n' '#!/bin/sh' 'exec "$TEST_PYTHON" "$@"' >bin/python3.12
            chmod +x bin/python3.12
            PATH="$PWD/bin:$PATH"
            uname() { echo Linux; }
            . "$INSTALLER_ROOT/install.sh"
        """, "test"], "--with-skillspector", "--with-guard")

    @unittest.skipUnless(POWERSHELL and (os.name == "nt" or shutil.which("python3.12"))
                         and sys.version_info >= (3, 12), "needs PowerShell and Python 3.12+")
    def test_powershell_security_options(self):
        self.security_options([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", """
            $ErrorActionPreference = 'Stop'
            Set-Variable -Name HOME -Value $env:HOME -Force
            $script = Get-Content -Raw -LiteralPath (Join-Path $env:INSTALLER_ROOT 'install.ps1')
            & ([scriptblock]::Create($script))
        """.rstrip()], "-WithSkillSpector", "-WithGuard")


if __name__ == "__main__":
    unittest.main()
