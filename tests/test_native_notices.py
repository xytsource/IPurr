from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from scripts.native_notices import fetch_notices, notice_specs, notice_warnings, validate_notice, version_number

BUILD = {
    "python_openssl": "OpenSSL 3.5.5 27 Jan 2026",
    "cryptography_openssl": "OpenSSL 4.1.1 1 Dec 2026",
    "python_expat": "expat_2.7.1",
    "python_zlib": "1.3.1",
    "python_zlib_ng": "2.2.5",
}


def fake_license(url):
    if "/openssl/" in url:
        return b"Apache License Version 2.0"
    if "/libexpat/" in url:
        return b"Copyright. Permission is hereby granted."
    return b"Copyright. Altered source versions."


class NativeNoticeTests(unittest.TestCase):
    def test_versions_and_deduplication(self):
        specs = notice_specs(BUILD)
        self.assertEqual(set(specs), {"OpenSSL-3.5.5", "OpenSSL-4.1.1", "Expat-2.7.1", "zlib-ng-2.2.5"})
        same = dict(BUILD, cryptography_openssl=BUILD["python_openssl"], python_zlib_ng=None)
        self.assertEqual(set(notice_specs(same)), {"OpenSSL-3.5.5", "Expat-2.7.1", "zlib-1.3.1"})

    def test_unsafe_or_unknown_versions_rejected(self):
        for value in ("../../secret", "1.2.3/evil", "1.2.3\n", "unknown"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                version_number(value)

    def test_download_and_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(len(notice_warnings(BUILD, directory)), 4)
            reader = Mock(side_effect=fake_license)
            self.assertEqual(fetch_notices(BUILD, directory, reader), [])
            self.assertEqual(notice_warnings(BUILD, directory), [])
            self.assertEqual(reader.call_count, 4)
            self.assertEqual(len(list(Path(directory).glob("*/SOURCE.txt"))), 4)
            self.assertEqual(fetch_notices(BUILD, directory, reader), [])
            self.assertEqual(reader.call_count, 4)

    def test_network_failure_and_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(len(fetch_notices(BUILD, directory, Mock(side_effect=OSError("offline")))), 4)
            self.assertEqual(len(notice_warnings(BUILD, directory)), 4)
            self.assertEqual(fetch_notices(BUILD, directory, fake_license), [])

    def test_invalid_response_not_saved(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(len(fetch_notices(BUILD, directory, Mock(return_value=b"<html>error</html>"))), 4)
            self.assertEqual(list(Path(directory).rglob("LICENSE.txt")), [])
            with self.assertRaises(ValueError):
                validate_notice(b"\x00copyright", ("copyright",))

    def test_existing_manual_license_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "OpenSSL-3.5.5" / "LICENSE.txt"
            path.parent.mkdir()
            path.write_bytes(b"unverified text")
            failures = fetch_notices(BUILD, directory, fake_license)
            self.assertEqual(len(failures), 1)
            self.assertEqual(path.read_bytes(), b"unverified text")
            self.assertEqual(len(notice_warnings(BUILD, directory)), 1)


SIGNATURE = "BY XYTSOURCE"
