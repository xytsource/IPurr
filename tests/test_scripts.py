import re
import unittest

from scripts.release_tools import ROOT, source_manifest

ENTRYPOINTS = {"setup.bat", "run.bat", "demo.bat", "test.bat", "build.bat", "package.bat"}


class ScriptTests(unittest.TestCase):
    def test_windows_entrypoints_are_grouped(self):
        self.assertEqual({path.name for path in (ROOT / "scripts").glob("*.bat")}, ENTRYPOINTS)
        self.assertEqual(list(ROOT.glob("*.bat")), [])

    def test_entrypoints_anchor_to_project_directory(self):
        for name in sorted(ENTRYPOINTS - {"demo.bat"}):
            with self.subTest(name=name):
                text = (ROOT / "scripts" / name).read_text(encoding="ascii")
                self.assertIn('pushd "%~dp0.." || exit /b 1', text)
                self.assertIn("popd\n", text)
                self.assertTrue(text.startswith("@echo off\nsetlocal EnableExtensions DisableDelayedExpansion\n"))
        demo = (ROOT / "scripts" / "demo.bat").read_text(encoding="ascii")
        self.assertIn('call "%~dp0run.bat" --demo', demo)
        self.assertIn("exit /b %errorlevel%", demo)

    def test_setup_and_entrypoint_commands(self):
        for name in ("run.bat", "test.bat", "build.bat"):
            text = (ROOT / "scripts" / name).read_text(encoding="ascii")
            self.assertIn('call "%CD%\\scripts\\setup.bat"\nif errorlevel 1 goto error', text)
        package = (ROOT / "scripts" / "package.bat").read_text(encoding="ascii")
        self.assertNotIn('call "%CD%\\scripts\\setup.bat"', package)
        self.assertIn("-m scripts.prepare_release %*", package)
        self.assertIn('if not exist ".venv314\\Scripts\\python.exe"', package)
        self.assertIn("-m scripts.build_windows", (ROOT / "scripts" / "build.bat").read_text(encoding="ascii"))

    def test_script_line_endings_and_fingerprint(self):
        manifest = source_manifest()
        for name in ENTRYPOINTS:
            script = ROOT / "scripts" / name
            self.assertIn(f"scripts/{name}", manifest)
            raw = script.read_bytes()
            self.assertTrue(raw.endswith(b"\n"))
            self.assertNotIn(b"\r", raw.replace(b"\r\n", b""))
        self.assertIn("*.bat text eol=crlf", (ROOT / ".gitattributes").read_text(encoding="utf-8"))

    def test_documented_script_paths_resolve(self):
        for name in ("README.md", "README.es.md", "docs/QA.md", "docs/RELEASE.md", "CHANGELOG.md"):
            content = (ROOT / name).read_text(encoding="utf-8")
            for script in re.findall(r"scripts[/\\]([A-Za-z_]+\.bat)", content):
                with self.subTest(document=name, script=script):
                    self.assertIn(script, ENTRYPOINTS)
                    self.assertTrue((ROOT / "scripts" / script).is_file())


SIGNATURE = "BY XYTSOURCE"
