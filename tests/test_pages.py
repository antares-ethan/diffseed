"""Verify the deterministic GitHub Pages demo build."""
import html
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "tools" / "build_pages.py"
ASSETS = ROOT / "skills" / "diffseed" / "assets"
REPO_URL = "https://github.com/antares-ethan/diffseed"


class PagesBuild(unittest.TestCase):
    def build(self, target):
        return subprocess.run(
            [sys.executable, str(BUILDER), "--out", str(target)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=35,
        )

    def test_pages_build_is_deterministic_subpath_safe_and_runnable(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            first = base / "site-a"
            second = base / "site-b"
            for out in (first, second):
                proc = self.build(out)
                self.assertEqual(proc.returncode, 0, proc.stderr)

            files_a = sorted(p.relative_to(first).as_posix() for p in first.rglob("*") if p.is_file())
            files_b = sorted(p.relative_to(second).as_posix() for p in second.rglob("*") if p.is_file())
            self.assertEqual(files_a, [".nojekyll", "index.html", "zh/index.html"])
            self.assertEqual(files_a, files_b)

            for rel in files_a:
                self.assertEqual((first / rel).read_bytes(), (second / rel).read_bytes(), rel)

            en_html = (first / "index.html").read_text(encoding="utf-8")
            zh_html = (first / "zh/index.html").read_text(encoding="utf-8")
            for text, alt_href in ((en_html, "./zh/"), (zh_html, "../")):
                self.assertNotIn("@@DATA@@", text)
                self.assertNotIn(str(ROOT), text)
                self.assertNotIn(str(base), text)
                self.assertIn(REPO_URL, text)
                self.assertIn(f'href="{alt_href}"', text)
                self.assertIn('rel="icon" type="image/svg+xml" href="data:image/svg+xml,', text)
                self.assertNotIn('href="/', text)
                self.assertIn('id="copyTest"', text)
                self.assertIn('id="fallbackTest"', text)

            # Extract the displayed regression test and confirm it separates old.mjs and new.mjs.
            match = re.search(r'<pre id="regressionTest">(.*?)</pre>', en_html, re.DOTALL)
            self.assertIsNotNone(match)
            code = html.unescape(match.group(1))
            self.assertIn('"../../skills/diffseed/assets/new.mjs"', code)
            test_file = base / "regression.test.mjs"
            test_file.write_text(code + "\n", encoding="utf-8")
            green = subprocess.run(
                ["node", "--test", str(test_file)],
                cwd=base,
                capture_output=True,
                env=dict(os.environ, DIFFSEED_MODULE=str(ASSETS / "old.mjs")),
                timeout=20,
            )
            red = subprocess.run(
                ["node", "--test", str(test_file)],
                cwd=base,
                capture_output=True,
                env=dict(os.environ, DIFFSEED_MODULE=str(ASSETS / "new.mjs")),
                timeout=20,
            )
            self.assertEqual(green.returncode, 0, green.stdout + green.stderr)
            self.assertEqual(red.returncode, 1, red.stdout + red.stderr)

    def test_pages_build_refuses_existing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "existing"
            out.mkdir()
            sentinel = out / "index.html"
            sentinel.write_text("keep", encoding="utf-8")
            proc = self.build(out)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")

    def test_pages_workflow_uses_official_actions_and_least_privilege(self):
        workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        for expected in (
            "contents: read",
            "pages: write",
            "id-token: write",
            "actions/configure-pages@v5",
            "actions/upload-pages-artifact@v3",
            "actions/deploy-pages@v4",
            "python3 tools/build_pages.py --out artifacts/site",
        ):
            self.assertIn(expected, workflow)
