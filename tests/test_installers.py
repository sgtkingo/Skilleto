"""Offline scope checks using a disposable home and a local source tree."""

import os
from pathlib import Path
import shutil
import subprocess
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


if __name__ == "__main__":
    unittest.main()
