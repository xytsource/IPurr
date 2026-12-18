import json
from pathlib import Path
import struct
import sys
from types import ModuleType
import xml.etree.ElementTree as ET
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from ipurr import __version__
from scripts import release_tools, prepare_release


def fake_exe(path, machine=0x8664):
    content = bytearray(128)
    content[:2] = b"MZ"
    content[60:64] = struct.pack("<I", 80)
    content[80:84] = b"PE\0\0"
    content[84:86] = struct.pack("<H", machine)
    path.write_bytes(content)


class ReleaseTests(unittest.TestCase):
    def test_pe_architecture(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "IPurr.exe"
            for machine, expected in ((0x8664, "x64"), (0x14C, "x86"), (0xAA64, "arm64")):
                fake_exe(path, machine)
                self.assertEqual(release_tools.pe_architecture(path), expected)
            fake_exe(path, 0xFFFF)
            with self.assertRaises(ValueError):
                release_tools.pe_architecture(path)
            path.write_bytes(b"MZ")
            with self.assertRaises(ValueError):
                release_tools.pe_architecture(path)

    def test_archive_inventory_contains_names_only(self):
        readers = ModuleType("PyInstaller.archive.readers")

        class Reader:
            def __init__(self, path):
                self.toc = {"sub/python312.dll": None, "other\\python312.dll": None,
                            "_rust.pyd": None, "assets/icon.png": None, "PYZ.pyz": None}

        readers.CArchiveReader = Reader
        with patch.dict(sys.modules, {"PyInstaller": ModuleType("PyInstaller"),
                                      "PyInstaller.archive": ModuleType("PyInstaller.archive"),
                                      "PyInstaller.archive.readers": readers}):
            self.assertEqual(release_tools.archive_binaries("example.exe"), ["_rust.pyd", "python312.dll"])

    def test_version_resources_match(self):
        root = release_tools.ROOT
        manifest = ET.parse(root / "ipurr.manifest")
        identity = manifest.getroot().find("{urn:schemas-microsoft-com:asm.v1}assemblyIdentity")
        self.assertEqual(identity.attrib["version"], __version__ + ".0")
        resource = (root / "scripts" / "version_info.txt").read_text(encoding="utf-8")
        self.assertIn("StringStruct('ProductVersion', '" + __version__ + "')", resource)
        self.assertIn("filevers=(" + ", ".join(__version__.split(".")) + ", 0)", resource)
        for name in ("README.md", "README.es.md", "CHANGELOG.md", "docs/RELEASE.md"):
            self.assertIn(__version__, (root / name).read_text(encoding="utf-8"))

    def test_notice_detection_and_deduplication(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            a, b, c = [root / name for name in ("LICENSE", "COPYING.txt", "NOTICE")]
            a.write_text("first")
            b.write_text("first")
            c.write_text("second")
            files = {}
            self.assertTrue(release_tools.notice_file(a))
            self.assertTrue(release_tools.notice_file(b))
            self.assertTrue(release_tools.notice_file(c))
            self.assertFalse(release_tools.notice_file("data.json"))
            self.assertEqual(release_tools.add_notices(files, "Example package", (a, b, c)), 2)
            self.assertTrue(all(name.startswith("licenses/Example-package/") for name in files))

    def test_distribution_notice_filter_excludes_python_modules(self):
        for path in (
            "packaging/licenses/__init__.py",
            "packaging/licenses/_spdx.py",
            "packaging/licenses/__pycache__/__init__.cpython-312.pyc",
            "setuptools/_vendor/packaging/licenses/_spdx.py",
            "package-1.0.dist-info/licenses/license.py",
            "package-1.0.dist-info/licenses/__pycache__/file.pyc",
            "package-1.0.dist-info/licenses/example.dll",
        ):
            with self.subTest(path=path):
                self.assertFalse(release_tools.distribution_notice_file(path))
        for path in (
            "package-1.0.dist-info/licenses/LICENSE",
            "package-1.0.dist-info/licenses/third_party/zlib.txt",
            "package/LICENSE.APACHE",
            "package/COPYING.txt",
            "package/NOTICE",
        ):
            with self.subTest(path=path):
                self.assertTrue(release_tools.distribution_notice_file(path))

    def test_zip_verified_and_private_files_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exe = root / "IPurr.exe"
            exe.write_bytes(b"test executable")
            (root / "secret.ipurr").write_bytes(b"private")
            path = root / "result.zip"
            digest = release_tools.write_zip(path, {"IPurr.exe": exe}, {"README.txt": "example"})
            self.assertEqual(digest, release_tools.sha256(path))
            with zipfile.ZipFile(path) as archive:
                self.assertEqual(set(archive.namelist()), {"IPurr.exe", "README.txt"})
                self.assertIsNone(archive.testzip())

    def test_zip_rejects_unsafe_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "result.zip"
            for name in ("../secret", "licenses/../../secret", "/root.txt", "C:/root.txt", "a\\b"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    release_tools.write_zip(path, {}, {name: "data"})
            self.assertFalse(path.exists())

    def test_build_fingerprint_rejects_stale_exe_environment_or_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "IPurr.exe"
            fake_exe(path)
            with patch.object(release_tools, "source_manifest", return_value={"IPurr.py": "abc"}) as source, \
                 patch.object(release_tools, "versions", return_value={"Pillow": "test"}) as versions:
                record = release_tools.build_record(path)
                release_tools.validate_build_record(record, path)
                self.assertEqual(record["version"], __version__)
                source.return_value = {"IPurr.py": "changed"}
                with self.assertRaisesRegex(ValueError, "changed since"):
                    release_tools.validate_build_record(record, path)
                source.return_value = {"IPurr.py": "abc"}
                versions.return_value = {"Pillow": "changed"}
                with self.assertRaisesRegex(ValueError, "environment changed"):
                    release_tools.validate_build_record(record, path)
                versions.return_value = {"Pillow": "test"}
                with path.open("ab") as stream:
                    stream.write(b"changed")
                with self.assertRaisesRegex(ValueError, "Executable does not match"):
                    release_tools.validate_build_record(record, path)

    def test_review_archive_and_final_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dist = root / "dist"
            dist.mkdir()
            exe = dist / "IPurr.exe"
            fake_exe(exe)
            rel = root / "release"
            record = {
                "architecture": "x64", "python": "3.12", "tcl": "8.6", "tk": "8.6",
                "cryptography_openssl": "test", "python_openssl": "test", "python_zlib": "test",
                "dependencies": {}, "pillow_features": {}, "exe_sha256": release_tools.sha256(exe),
            }
            (dist / "build-info.json").write_text(json.dumps(record), encoding="utf-8")
            with patch.object(prepare_release, "DIST", dist), patch.object(prepare_release, "RELEASE", rel), \
                 patch.object(prepare_release, "EXE", exe), \
                 patch.object(prepare_release, "validate_build_record"), \
                 patch.object(prepare_release, "archive_binaries", return_value=["python312.dll"]), \
                 patch.object(prepare_release, "notice_warnings", return_value=[]), \
                 patch.object(prepare_release, "collect_notices", return_value=({}, ["missing"])) as notices:
                path, digest, warnings = prepare_release.prepare()
                self.assertTrue(path.name.endswith("-REVIEW.zip"))
                self.assertEqual(digest, release_tools.sha256(path))
                self.assertEqual(warnings, ["missing"])
                self.assertTrue((rel / "Revision_release.txt").is_file())
                with zipfile.ZipFile(path) as archive:
                    self.assertIn("REVIEW_ONLY.txt", archive.namelist())
                    self.assertNotIn("Revision_release.txt", archive.namelist())
                with self.assertRaises(ValueError):
                    prepare_release.prepare(final=True, reviewed=True)
                notices.return_value = ({}, [])
                with self.assertRaises(ValueError):
                    prepare_release.prepare(final=True, reviewed=False)
                final, digest, _ = prepare_release.prepare(final=True, reviewed=True)
                with zipfile.ZipFile(final) as archive:
                    self.assertNotIn("REVIEW_ONLY.txt", archive.namelist())
                    self.assertIn("LICENSE", archive.namelist())
                    self.assertIn("WINDOWS_BINARY_TERMS.txt", archive.namelist())
                self.assertIn(digest, (rel / (final.name + ".sha256")).read_text())

    def test_build_source_manifest_has_no_personal_data(self):
        manifest = release_tools.source_manifest()
        self.assertIn("IPurr.py", manifest)
        self.assertIn("scripts/version_info.txt", manifest)
        self.assertIn("assets/IPurr.ico", manifest)
        self.assertTrue(all(not path.endswith((".ipurr", ".ipurrbackup", ".exe", ".log"))
                            and "__pycache__" not in path and "settings.json" not in path
                            for path in manifest))


SIGNATURE = "BY XYTSOURCE"
