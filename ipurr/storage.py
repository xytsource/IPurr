import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import tempfile
from datetime import datetime, timezone
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

from .model import State, MAX_BYTES, ValidationError

LOCAL_MAGIC = b"IPURR-DPAPI\x01"
BACKUP_MAGIC = b"IPURR-BACKUP\x01"
MAX_FILE = MAX_BYTES + 65536


class StorageError(Exception):
    pass


class RecoveryRequired(StorageError):
    def __init__(self, backup):
        super().__init__("recovery_required")
        self.backup = backup


class AlreadyRunning(StorageError):
    pass


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


class DPAPI:
    def __init__(self):
        if os.name != "nt":
            raise StorageError("windows_required")
        self.crypt = ctypes.WinDLL("crypt32", use_last_error=True)
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.crypt.CryptProtectData.argtypes = [
            ctypes.POINTER(Blob), wintypes.LPCWSTR, ctypes.POINTER(Blob),
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob),
        ]
        self.crypt.CryptProtectData.restype = wintypes.BOOL
        self.crypt.CryptUnprotectData.argtypes = [
            ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.POINTER(Blob),
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob),
        ]
        self.crypt.CryptUnprotectData.restype = wintypes.BOOL
        self.kernel.LocalFree.argtypes = [ctypes.c_void_p]
        self.kernel.LocalFree.restype = ctypes.c_void_p

    def transform(self, value, encrypt):
        buf = (ctypes.c_ubyte * len(value)).from_buffer_copy(value)
        src = Blob(len(value), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
        out = Blob()
        method = self.crypt.CryptProtectData if encrypt else self.crypt.CryptUnprotectData
        description = "IPurr" if encrypt else None
        if not method(ctypes.byref(src), description, None, None, None, 1, ctypes.byref(out)):
            raise StorageError("protect_failed" if encrypt else "decrypt_failed")
        try:
            return ctypes.string_at(out.data, out.size)
        finally:
            self.kernel.LocalFree(ctypes.cast(out.data, ctypes.c_void_p))

    def encrypt(self, value):
        return self.transform(value, True)

    def decrypt(self, value):
        return self.transform(value, False)


def atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".ipurr-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        if os.name != "nt":
            try:
                fd = os.open(path.parent, os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            except OSError:
                pass
    finally:
        try:
            os.unlink(temp)
        except FileNotFoundError:
            pass


def limited_read(path, limit=MAX_FILE):
    with Path(path).open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise StorageError("invalid_data")
    return data


class Vault:
    def __init__(self, folder, codec):
        self.folder = Path(folder)
        self.file = self.folder / "vault.ipurr"
        self.backup = self.folder / "vault.previous.ipurr"
        self.codec = codec
        self.last_payload = None

    def encode(self, state):
        return LOCAL_MAGIC + self.codec.encrypt(state.to_bytes())

    def decode(self, payload):
        if not payload.startswith(LOCAL_MAGIC):
            raise StorageError("invalid_data")
        return State.from_bytes(self.codec.decrypt(payload[len(LOCAL_MAGIC):]))

    def load(self):
        if self.file.exists():
            try:
                data = limited_read(self.file)
                state = self.decode(data)
                self.last_payload = data
                return state
            except (StorageError, ValidationError, OSError):
                pass
        elif not self.backup.exists():
            self.last_payload = None
            return State.empty()
        if self.backup.exists():
            try:
                data = limited_read(self.backup)
                state = self.decode(data)
            except (StorageError, ValidationError, OSError):
                pass
            else:
                raise RecoveryRequired(state)
        raise StorageError("vault_unreadable")

    def restore(self, state):
        payload = self.encode(state)
        if self.file.exists():
            damaged = self.folder / ("vault.damaged-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f") + ".ipurr")
            atomic_write(damaged, limited_read(self.file))
        atomic_write(self.file, payload)
        self.last_payload = payload

    def save(self, state):
        payload = self.encode(state)
        if self.file.exists():
            current = limited_read(self.file)
            if self.last_payload is None or current != self.last_payload:
                raise StorageError("vault_changed")
            atomic_write(self.backup, current)
        elif self.last_payload is not None:
            raise StorageError("vault_changed")
        atomic_write(self.file, payload)
        self.last_payload = payload


def password_key(password, salt):
    if not isinstance(password, str) or not 10 <= len(password) <= 256:
        raise ValidationError("invalid_password")
    try:
        raw = password.encode("utf-8")
    except UnicodeError:
        raise ValidationError("invalid_password") from None
    return hashlib.scrypt(raw, salt=salt, n=32768, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)


def backup_encrypt(state, password):
    salt, nonce = os.urandom(16), os.urandom(12)
    header = BACKUP_MAGIC + salt + nonce
    return header + AESGCM(password_key(password, salt)).encrypt(nonce, state.to_bytes(), header)


def backup_decrypt(payload, password):
    if not isinstance(payload, bytes) or len(payload) > MAX_FILE or not payload.startswith(BACKUP_MAGIC):
        raise StorageError("invalid_backup")
    start = len(BACKUP_MAGIC)
    if len(payload) < start + 28 + 16:
        raise StorageError("invalid_backup")
    salt, nonce = payload[start:start + 16], payload[start + 16:start + 28]
    header = payload[:start + 28]
    try:
        raw = AESGCM(password_key(password, salt)).decrypt(nonce, payload[start + 28:], header)
    except InvalidTag:
        raise StorageError("backup_password") from None
    return State.from_bytes(raw)


class InstanceLock:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.stream = None

    def acquire(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        stream = (self.folder / "ipurr.lock").open("a+b")
        try:
            if os.name == "nt":
                import msvcrt
                if stream.seek(0, 2) == 0:
                    stream.write(b"0")
                    stream.flush()
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            stream.close()
            raise AlreadyRunning("already_running") from None
        self.stream = stream

    def close(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None


def app_folder():
    local = os.environ.get("LOCALAPPDATA")
    if not local or os.name != "nt":
        raise StorageError("windows_required")
    return Path(local) / "XYTSOURCE" / "IPurr"


def read_settings(folder):
    try:
        data = json.loads(limited_read(Path(folder) / "settings.json", 8192))
        if not isinstance(data, dict):
            return {}
        return data
    except (OSError, ValueError, StorageError, RecursionError):
        return {}


def save_settings(folder, settings):
    atomic_write(Path(folder) / "settings.json", json.dumps(settings, separators=(",", ":")).encode("utf-8"))


SIGNATURE = "BY XYTSOURCE"
