"""Exercise both installation targets in disposable directories."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = "diffseed"


class Installer(unittest.TestCase):
    def test_project_install_from_another_directory_and_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as name:
            project = Path(name) / "project with spaces"
            project.mkdir()
            command = [sys.executable, str(ROOT / "install.py"), "both", "--project"]
            subprocess.run(command, cwd=project, check=True, capture_output=True)
            for host in (".agents", ".claude"):
                dest = project / host / "skills" / SKILL
                self.assertEqual((dest / "SKILL.md").read_bytes(),
                                 (ROOT / "skills" / SKILL / "SKILL.md").read_bytes())
                self.assertFalse((dest / "__pycache__").exists())
                result = subprocess.run(
                    [sys.executable, str(dest / "scripts" / (SKILL + ".py")), "--version"],
                    cwd=project, check=True, text=True, capture_output=True)
                self.assertRegex(result.stdout, r"^\d+\.\d+\.\d+")
            local = project / ".agents" / "skills" / SKILL / "SKILL.md"
            local.write_text("my custom version", encoding="utf-8")
            again = subprocess.run(command, cwd=project, text=True, capture_output=True)
            self.assertEqual(again.returncode, 2)
            self.assertIn("Refusing to overwrite", again.stderr)
            self.assertEqual(local.read_text(encoding="utf-8"), "my custom version")
