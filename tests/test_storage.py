import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from ipurr.model import Record, State, ValidationError
from ipurr.storage import (AlreadyRunning, DPAPI, InstanceLock, RecoveryRequired, StorageError, Vault,
                           atomic_write, backup_decrypt, backup_encrypt, limited_read, read_settings, save_settings)


class TestCodec:
    def __init__(self):
        self.aead = AESGCM(AESGCM.generate_key(bit_length=256))

    def encrypt(self, data):
        nonce = os.urandom(12)
        return nonce + self.aead.encrypt(nonce, data, None)

    def decrypt(self, data):
        try:
            return self.aead.decrypt(data[:12], data[12:], None)
        except (InvalidTag, ValueError):
            raise StorageError("decrypt_failed") from None


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)
        self.codec = TestCodec()
        self.vault = Vault(self.path, self.codec)
        self.state = self.vault.load()
        self.record = Record.create(self.state.groups[0].id, "Private camera", "192.0.2.100", 80, note="Private note")
        self.updated = self.state.upsert(self.record)

    def tearDown(self):
        self.temp.cleanup()

    def test_local_file_encrypted(self):
        self.vault.save(self.updated)
        payload = self.vault.file.read_bytes()
        for secret in (b"Private camera", b"192.0.2.100", b"Private note"):
            self.assertNotIn(secret, payload)
        self.assertEqual(Vault(self.path, self.codec).load(), self.updated)

    def test_backup_previous(self):
        self.vault.save(self.state)
        self.vault.save(self.updated)
        self.assertEqual(self.vault.decode(self.vault.backup.read_bytes()), self.state)
        self.assertEqual(self.vault.load(), self.updated)

    def test_recovery_corruption(self):
        self.vault.save(self.state)
        self.vault.save(self.updated)
        self.vault.file.write_bytes(b"corrupt")
        recovered = Vault(self.path, self.codec)
        with self.assertRaises(RecoveryRequired) as result:
            recovered.load()
        self.assertEqual(result.exception.backup, self.state)
        self.assertEqual(self.vault.file.read_bytes(), b"corrupt")
        recovered.restore(result.exception.backup)
        self.assertEqual(recovered.load(), self.state)
        self.assertEqual(next(self.path.glob("vault.damaged-*")).read_bytes(), b"corrupt")

    def test_recovery_missing_main(self):
        self.vault.save(self.state)
        self.vault.save(self.updated)
        self.vault.file.unlink()
        with self.assertRaises(RecoveryRequired):
            Vault(self.path, self.codec).load()

    def test_no_silent_reset(self):
        self.vault.file.write_bytes(b"corrupt")
        with self.assertRaises(StorageError):
            Vault(self.path, self.codec).load()
        self.assertEqual(self.vault.file.read_bytes(), b"corrupt")

    def test_wrong_key(self):
        self.vault.save(self.updated)
        with self.assertRaises(StorageError):
            Vault(self.path, TestCodec()).load()

    def test_external_change_protected(self):
        self.vault.save(self.updated)
        self.vault.file.write_bytes(b"changed")
        with self.assertRaises(StorageError):
            self.vault.save(self.state)
        self.assertEqual(self.vault.file.read_bytes(), b"changed")

    def test_external_deletion_protected(self):
        self.vault.save(self.updated)
        self.vault.file.unlink()
        with self.assertRaises(StorageError):
            self.vault.save(self.state)
        self.assertFalse(self.vault.file.exists())

    def test_interrupted_replace(self):
        path = self.path / "test"
        path.write_bytes(b"old")
        with patch("ipurr.storage.os.replace", side_effect=OSError("simulated disk failure")):
            with self.assertRaises(OSError):
                atomic_write(path, b"new")
        self.assertEqual(path.read_bytes(), b"old")
        self.assertEqual(list(self.path.glob(".ipurr-*.tmp")), [])

    def test_backup_failure_leaves_primary(self):
        self.vault.save(self.updated)
        old = self.vault.file.read_bytes()
        with patch("ipurr.storage.atomic_write", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.vault.save(self.state)
        self.assertEqual(self.vault.file.read_bytes(), old)
        self.assertEqual(self.vault.last_payload, old)

    def test_portable_backup_password_and_tamper(self):
        payload = backup_encrypt(self.updated, "test-password-2026")
        self.assertNotIn(b"Private camera", payload)
        self.assertNotIn(b"192.0.2.100", payload)
        self.assertEqual(backup_decrypt(payload, "test-password-2026"), self.updated)
        with self.assertRaises(StorageError):
            backup_decrypt(payload, "wrong-password-2026")
        with self.assertRaises(StorageError):
            backup_decrypt(payload[:-1] + bytes([payload[-1] ^ 1]), "test-password-2026")

    def test_backup_randomized(self):
        a = backup_encrypt(self.updated, "test-password-2026")
        b = backup_encrypt(self.updated, "test-password-2026")
        self.assertNotEqual(a, b)
        self.assertEqual(backup_decrypt(a, "test-password-2026"), backup_decrypt(b, "test-password-2026"))

    def test_invalid_backup(self):
        with self.assertRaises(StorageError):
            backup_decrypt(b"invalid", "test-password-2026")
        with self.assertRaises(ValidationError):
            backup_encrypt(self.updated, "short")

    def test_read_limit(self):
        path = self.path / "large"
        path.write_bytes(b"x"*11)
        with self.assertRaises(StorageError):
            limited_read(path, 10)

    def test_single_instance(self):
        first, second = InstanceLock(self.path), InstanceLock(self.path)
        first.acquire()
        try:
            with self.assertRaises(AlreadyRunning):
                second.acquire()
        finally:
            first.close()
        second.acquire()
        second.close()

    def test_settings_corruption(self):
        save_settings(self.path, {"lang": "en", "theme": "dark", "geometry": [0, 0, 800, 500]})
        self.assertEqual(read_settings(self.path)["lang"], "en")
        (self.path / "settings.json").write_bytes(b"invalid")
        self.assertEqual(read_settings(self.path), {})


@unittest.skipUnless(os.name == "nt", "Requires Windows DPAPI")
class WindowsDPAPITests(unittest.TestCase):
    def test_roundtrip(self):
        codec = DPAPI()
        raw = b"IPurr DPAPI self-test"
        encrypted = codec.encrypt(raw)
        self.assertNotEqual(encrypted, raw)
        self.assertEqual(codec.decrypt(encrypted), raw)
        with self.assertRaises(StorageError):
            codec.decrypt(encrypted[:10])

    def test_windows_vault(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = Vault(tmp, DPAPI())
            state = vault.load()
            state = state.upsert(Record.create(state.groups[0].id, "Test", "192.0.2.10", 80))
            vault.save(state)
            self.assertNotIn(b"192.0.2.10", vault.file.read_bytes())
            self.assertEqual(Vault(tmp, DPAPI()).load(), state)
