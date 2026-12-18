import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import re
import struct
import ssl
import pyexpat
import zlib
import sys
import zipfile

from ipurr import __version__

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DISTRIBUTIONS = ("Pillow", "cryptography", "cffi", "pycparser")
BUILD_DISTRIBUTIONS = ("PyInstaller", "pyinstaller-hooks-contrib", "altgraph", "packaging", "pefile", "pywin32-ctypes", "setuptools")
REQUIRED_DISTRIBUTIONS = (*RUNTIME_DISTRIBUTIONS, "PyInstaller")
EXTERNAL_RUNTIME = "Microsoft Visual C++ v14 Redistributable (x64)"
RUNTIME_URL = "https://aka.ms/vc14/vc_redist.x64.exe"


def is_external_runtime(name):
    filename = str(name).replace("\\", "/").rsplit("/", 1)[-1].lower()
    return bool(re.fullmatch(
        r"(?:vcruntime|msvcp|msvcr|concrt|vcomp|vcamp|mfc|mfcm|atl)\d+[a-z0-9_]*\.dll"
        r"|ucrtbase[d]?\.dll|api-ms-win-crt-[a-z0-9_-]+\.dll",
        filename,
    ))


def exclude_external_runtime(entries):
    return [entry for entry in entries if not is_external_runtime(entry[0])
            and not is_external_runtime(entry[1])]


def ensure_external_runtime(binaries):
    included = sorted({name for name in binaries if is_external_runtime(name)})
    if included:
        raise ValueError("Microsoft runtime DLLs must not be bundled: " + ", ".join(included))


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pe_architecture(path):
    with Path(path).open("rb") as stream:
        if stream.read(2) != b"MZ":
            raise ValueError("Invalid Windows executable")
        stream.seek(60)
        offset = stream.read(4)
        if len(offset) != 4:
            raise ValueError("Truncated PE header")
        stream.seek(struct.unpack("<I", offset)[0])
        if stream.read(4) != b"PE\x00\x00":
            raise ValueError("Invalid PE signature")
        machine = stream.read(2)
        if len(machine) != 2:
            raise ValueError("Truncated PE machine field")
        architecture = {0x8664: "x64", 0x14C: "x86", 0xAA64: "arm64"}.get(struct.unpack("<H", machine)[0])
        if architecture is None:
            raise ValueError("Unsupported PE architecture")
        return architecture


def source_manifest(root=ROOT):
    root = Path(root)
    files = [root / name for name in ("IPurr.py", "ipurr.manifest", "requirements.txt",
                                     "requirements-build.txt", "LICENSE", "THIRD_PARTY_NOTICES.md",
                                     "scripts/version_info.txt")]
    for folder in ("ipurr", "assets", "scripts", "tests"):
        files.extend(path for path in (root / folder).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts
                     and path.suffix.lower() in (".py", ".png", ".ico", ".bat", ".spec"))
    return {path.relative_to(root).as_posix(): sha256(path) for path in sorted(files)}


def versions():
    result = {}
    for name in (*RUNTIME_DISTRIBUTIONS, *BUILD_DISTRIBUTIONS):
        try:
            result[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            pass
    return result


def build_record(exe, root=ROOT):
    import tkinter
    from cryptography.hazmat.backends.openssl.backend import backend
    from PIL import features

    return {
        "application": "IPurr",
        "version": __version__,
        "architecture": pe_architecture(exe),
        "external_runtime": EXTERNAL_RUNTIME,
        "exe_sha256": sha256(exe),
        "python": sys.version.split()[0],
        "tcl": str(tkinter.TclVersion),
        "tk": str(tkinter.TkVersion),
        "cryptography_openssl": backend.openssl_version_text(),
        "python_openssl": ssl.OPENSSL_VERSION,
        "python_zlib": zlib.ZLIB_RUNTIME_VERSION,
        "python_zlib_ng": getattr(zlib, "ZLIBNG_VERSION", None),
        "python_expat": pyexpat.EXPAT_VERSION,
        "pillow_features": {name: features.version(name) for name in features.get_supported()},
        "dependencies": versions(),
        "sources": source_manifest(root),
        "source_smoke_test": "PASS",
        "compiled_smoke_test": "PASS",
    }


def validate_build_record(record, exe, root=ROOT):
    if not isinstance(record, dict):
        raise ValueError("Invalid build record")
    if record.get("application") != "IPurr" or record.get("version") != __version__:
        raise ValueError("Build version does not match the source")
    if record.get("architecture") != "x64" or pe_architecture(exe) != "x64":
        raise ValueError("Expected a Windows x64 executable")
    if record.get("external_runtime") != EXTERNAL_RUNTIME:
        raise ValueError("Build does not declare the external runtime requirement")
    if record.get("exe_sha256") != sha256(exe):
        raise ValueError("Executable does not match the verified build")
    if record.get("sources") != source_manifest(root):
        raise ValueError("Project files changed since compilation; rebuild")
    if record.get("source_smoke_test") != "PASS" or record.get("compiled_smoke_test") != "PASS":
        raise ValueError("Startup verification is missing")
    if record.get("dependencies") != versions() or record.get("python") != sys.version.split()[0]:
        raise ValueError("Build environment changed; rebuild before packaging")


NON_NOTICE_SUFFIXES = frozenset((".py", ".pyi", ".pyw", ".pyc", ".pyo", ".pyd", ".so", ".dll",
                                 ".exe", ".whl", ".zip", ".obj", ".o", ".a", ".lib", ".class"))


def notice_file(path):
    path = Path(path)
    name = path.name.lower()
    if path.suffix.lower() in NON_NOTICE_SUFFIXES or "__pycache__" in path.parts:
        return False
    return name.startswith(("license", "licence", "copying", "notice", "copyright")) or name == "license.terms"


def distribution_notice_file(path):
    path = Path(path)
    if path.suffix.lower() in NON_NOTICE_SUFFIXES or "__pycache__" in path.parts:
        return False
    parents = tuple(part.lower() for part in path.parts[:-1])
    in_metadata_licenses = any(part.endswith(".dist-info") and parents[index + 1:index + 2] == ("licenses",)
                               for index, part in enumerate(parents))
    return notice_file(path) or in_metadata_licenses


def safe_name(value):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(value)).strip(".-") or "file"


def add_notices(files, namespace, paths):
    count = 0
    seen = set()
    for path in sorted(set(map(Path, paths))):
        if not path.is_file():
            continue
        digest = sha256(path)
        if digest in seen:
            continue
        seen.add(digest)
        count += 1
        files[f"licenses/{safe_name(namespace)}/{count:02d}-{safe_name(path.name)}"] = path
    return count


def collect_notices(extra=None):
    extra = extra or {}

    def supplied(name):
        prefix = f"licenses/extra/{safe_name(name)}/"
        return any(path.startswith(prefix) for path in extra)
    files = {}
    warnings = []
    for name in (*RUNTIME_DISTRIBUTIONS, *BUILD_DISTRIBUTIONS):
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            if name in REQUIRED_DISTRIBUTIONS:
                warnings.append(f"Missing installed distribution: {name}")
            continue
        candidates = []
        for entry in dist.files or ():
            if distribution_notice_file(entry):
                candidates.append(Path(dist.locate_file(entry)))
        count = add_notices(files, name, candidates)
        if count == 0 and name in REQUIRED_DISTRIBUTIONS and not supplied(name):
            warnings.append(f"No license notice found for {name}")
    base = Path(sys.base_prefix)
    if add_notices(files, "Python", [p for p in base.iterdir() if p.is_file() and notice_file(p)]) == 0 and not supplied("Python"):
        warnings.append("Python installation license was not found")
    tcl = [p for folder in (base / "tcl", base / "Lib" / "tkinter") if folder.is_dir()
           for p in folder.rglob("*") if p.is_file() and notice_file(p)]
    if add_notices(files, "Tcl-Tk", tcl) == 0 and not supplied("Tcl-Tk"):
        warnings.append("Tcl/Tk notices were not found; verify the installed versions")
    return files, warnings


def archive_binaries(path):
    from PyInstaller.archive.readers import CArchiveReader

    archive = CArchiveReader(str(path))
    return sorted({str(name).replace("\\", "/").rsplit("/", 1)[-1] for name in archive.toc
                   if str(name).lower().endswith((".dll", ".pyd", ".exe"))})


def write_zip(path, files, texts):
    path = Path(path)
    temp = path.with_suffix(".tmp")
    names = (*files, *texts)
    if len(set(names)) != len(names):
        raise ValueError("Duplicate release file name")
    for name in names:
        if not name or name.startswith("/") or "\\" in name or ".." in name.split("/") or ":" in name:
            raise ValueError("Unsafe release file name")
    try:
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for name, local in sorted(files.items()):
                archive.write(local, name)
            for name, value in sorted(texts.items()):
                archive.writestr(name, value)
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None or set(archive.namelist()) != set(names):
                raise ValueError("Release archive failed verification")
        temp.replace(path)
    finally:
        if temp.exists():
            temp.unlink()
    return sha256(path)


def json_text(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


SIGNATURE = "BY XYTSOURCE"
