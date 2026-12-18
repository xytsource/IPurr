import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from scripts import build_windows, release_tools, prepare_release


class ExternalRuntimeTests(unittest.TestCase):
    def test_matches_runtime_families_only(self):
        for name in (
            "VCRUNTIME140.dll", "vcruntime140_1.dll", "DLLs\\MSVCP140_2.DLL",
            "concrt140.dll", "ucrtbase.dll", "api-ms-win-crt-runtime-l1-1-0.dll",
        ):
            with self.subTest(name=name):
                self.assertTrue(release_tools.is_external_runtime(name))
        for name in ("python314.dll", "libcrypto-3.dll", "libtommath.dll", "_tkinter.pyd", "zlib1.dll"):
            with self.subTest(name=name):
                self.assertFalse(release_tools.is_external_runtime(name))

    def test_excludes_destination_and_source_aliases(self):
        entries = [
            ("VCRUNTIME140.dll", "C:/Python/VCRUNTIME140.dll", "BINARY"),
            ("nested/runtime.dll", "C:/Python/VCRUNTIME140_1.dll", "BINARY"),
            ("_tkinter.pyd", "C:/Python/DLLs/_tkinter.pyd", "EXTENSION"),
        ]
        self.assertEqual(release_tools.exclude_external_runtime(entries), [entries[-1]])

    def test_archive_gate_detects_bundled_runtime(self):
        release_tools.ensure_external_runtime(["python314.dll", "_tkinter.pyd"])
        with self.assertRaisesRegex(ValueError, "VCRUNTIME140.dll"):
            release_tools.ensure_external_runtime(["python314.dll", "VCRUNTIME140.dll"])

    def test_spec_filters_binaries_and_data_and_keeps_windowed_exe(self):
        spec = release_tools.ROOT / "scripts" / "ipurr.spec"
        runtime = ("vcruntime140.dll", "vcruntime140.dll", "BINARY")
        kept = ("python314.dll", "python314.dll", "BINARY")
        data = ("assets/icon.png", "assets/icon.png", "DATA")
        analysis = SimpleNamespace(binaries=[runtime, kept], datas=[runtime, data],
                                   pure=[], scripts=[])
        with patch.object(sys, "path", list(sys.path)):
            result = runpy.run_path(str(spec), init_globals={
                "SPECPATH": str(spec.parent), "Analysis": lambda *args, **kwargs: analysis,
                "PYZ": lambda *args: args, "EXE": lambda *args, **kwargs: (args, kwargs),
            })
        args, kwargs = result["exe"]
        self.assertEqual(args[2], [kept])
        self.assertEqual(args[3], [data])
        self.assertEqual(kwargs["name"], "IPurr")
        self.assertFalse(kwargs["console"])
        self.assertIn("scripts/ipurr.spec", release_tools.source_manifest())

    def test_compiled_smoke_uses_only_system_path_and_new_working_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "startup.log"
            with patch.dict(os.environ, {"SystemRoot": "C:/Windows", "PYTHONPATH": "C:/Python",
                                         "PATH": "C:/Python", "VIRTUAL_ENV": "C:/venv"}), \
                 patch.object(build_windows, "run") as run:
                run.side_effect = lambda *args, **kwargs: report.write_text("PASS\n")
                build_windows.smoke(["IPurr.exe"], report, isolated=True)
                env = run.call_args.kwargs["env"]
                self.assertNotIn("PYTHONPATH", env)
                self.assertNotIn("VIRTUAL_ENV", env)
                self.assertNotIn("C:/Python", env["PATH"])
                self.assertIn("System32", env["PATH"])
                self.assertNotEqual(run.call_args.kwargs["cwd"], release_tools.ROOT)

    def test_release_instructions_link_original_runtime(self):
        self.assertIn(release_tools.RUNTIME_URL, prepare_release.quick_start())
        self.assertIn("WINDOWS_BINARY_TERMS.txt", prepare_release.quick_start())
        self.assertIn("MIT license", prepare_release.windows_binary_terms())


SIGNATURE = "BY XYTSOURCE"
