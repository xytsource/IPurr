import argparse
import json
import os
from pathlib import Path
import sys

from ipurr import __version__
from .native_notices import fetch_notices, notice_warnings
from .release_tools import (ROOT, EXTERNAL_RUNTIME, RUNTIME_URL, archive_binaries, collect_notices, ensure_external_runtime, json_text,
                            safe_name, sha256, validate_build_record, write_zip)

RELEASE = ROOT / "release"
DIST = ROOT / "dist"
EXE = DIST / "IPurr.exe"


def extra_notices(directory):
    directory = Path(directory)
    result = {}
    if directory.is_dir():
        for path in sorted(directory.rglob("*")):
            if path.is_file() and not path.is_symlink() and path.suffix.lower() in (".txt", ".md", ".license", ".html", ""):
                relative = "/".join(safe_name(part) for part in path.relative_to(directory).parts)
                if relative in result:
                    raise ValueError("Duplicate extra license filename")
                result[relative] = path
    return {f"licenses/extra/{name}": path for name, path in result.items()}


def quick_start():
    return """IPurr | Windows x64

Extract this ZIP into a folder and double-click IPurr.exe.
Python is not required for a compiled build.
The Microsoft Visual C++ v14 Redistributable (x64) must be installed separately
if the required system runtime is unavailable or outdated. Download it from
Microsoft: https://aka.ms/vc14/vc_redist.x64.exe
Read WINDOWS_BINARY_TERMS.txt before using or redistributing the executable.

IPurr starts with an empty address inventory. The application saves its
encrypted vault under %LOCALAPPDATA%\\XYTSOURCE\\IPurr, not in this folder.
Use encrypted backups when moving data to another Windows user or computer.
Do not lose the backup password.

The project is a public preview. Use test data first and keep backups.
The executable is not code-signed. Verify the release checksum and source.
The names, notes, addresses and exports you enter can be sensitive;
do not attach them to public issues.

Español:
Extrae el ZIP completo y ejecuta IPurr.exe. No necesitas instalar Python.
Si el runtime de Microsoft Visual C++ v14 x64 no esta instalado o esta
desactualizado, obtenlo por separado desde el enlace oficial indicado arriba.
Lee WINDOWS_BINARY_TERMS.txt antes de utilizar o redistribuir el ejecutable.
Los datos personales se guardan cifrados en tu perfil de Windows.
Para moverlos a otro equipo, exporta un respaldo cifrado y conserva su clave.
La aplicación no está firmada digitalmente; verifica el origen y el SHA-256.

MIT License | XYTSOURCE
"""


def windows_binary_terms():
    return """IPurr | Windows binary distribution

The MIT license covers the original IPurr source code. Other components
remain subject to their respective licenses. The compiled Windows package
contains Python and associated libraries; their license notices accompany it.

The Microsoft Visual C++ runtime DLLs are not shipped as separate binaries
in this executable. Install the official Microsoft runtime separately if
needed, under the Microsoft license applicable to that installation.

The Python Windows binary license also includes additional conditions for
Microsoft Distributable Code embedded by linking. By using or redistributing
this Windows binary, you agree to comply with those additional conditions
in the accompanying Python license. If you do not agree, do not use or
redistribute the compiled binary. Distributors must pass on the applicable
protective terms to their users as required by that license.

These conditions do not replace the MIT license of the original source.
"""


def report_text(build, binaries, files, warnings, digest):
    return "\n".join([
        f"IPurr v{__version__} — private release review",
        f"Arquitectura: {build['architecture']}",
        f"Runtime externo requerido: {EXTERNAL_RUNTIME}",
        f"Descarga oficial: {RUNTIME_URL}",
        "DLL de runtime de Microsoft incluidas como archivos: ninguna (verificacion automatica).",
        f"Python: {build['python']}",
        f"Tcl: {build['tcl']}; Tk: {build['tk']}",
        f"OpenSSL de cryptography: {build['cryptography_openssl']}",
        f"OpenSSL de Python: {build['python_openssl']}",
        f"zlib de Python: {build['python_zlib']}",
        f"zlib-ng de Python: {build.get('python_zlib_ng') or 'no detectado'}",
        f"Expat de Python: {build.get('python_expat', 'no detectado')}",
        "Componentes de Pillow disponibles en el entorno:",
        *[f"{name}: {version or 'sin version expuesta'}" for name, version in sorted(build["pillow_features"].items())],
        "Dependencias instaladas en el entorno verificado (no todas se empaquetan):",
        *[f"{name}: {version}" for name, version in sorted(build["dependencies"].items())],
        "",
        "Binarios en el EXE (nombres solamente):",
        *binaries,
        "",
        "Avisos de licencia recopilados:",
        *sorted(name for name in files if name.startswith("licenses/")),
        "",
        "Advertencias:",
        *(warnings or ["Sin faltantes automaticos detectados; revision manual pendiente."]),
        "",
        "Revisar antes de distribuir:",
        "- Licencias de Python, Tcl/Tk, Pillow, cryptography, cffi y pycparser.",
        "- Bibliotecas nativas vinculadas estaticamente a Pillow y cryptography, incluido OpenSSL.",
        "- Condiciones de Microsoft para codigo incorporado por enlace en los binarios de Python, y avisos de terceros.",
        "- Prueba del ZIP en un equipo Windows limpio sin Python, con el runtime oficial x64 instalado por separado.",
        "- Verificar que no haya datos personales en ningun archivo adicional.",
        "",
        f"SHA-256 EXE: {build['exe_sha256']}",
        f"SHA-256 ZIP: {digest}",
        "Este inventario no es una autorizacion legal. No subir el informe ni el ZIP de revision.",
        "",
    ])


def prepare(final=False, reviewed=False, fetch_native=False):
    build = json.loads((DIST / "build-info.json").read_text(encoding="utf-8"))
    validate_build_record(build, EXE)
    binaries = archive_binaries(EXE)
    if not binaries:
        raise ValueError("No binary inventory could be obtained from the executable")
    ensure_external_runtime(binaries)
    notice_directory = RELEASE / "notices-extra"
    download_warnings = fetch_notices(build, notice_directory) if fetch_native else []
    extra = extra_notices(notice_directory)
    files, warnings = collect_notices(extra)
    warnings.extend(download_warnings)
    warnings.extend(notice_warnings(build, notice_directory))
    files.update(extra)
    files.update({"IPurr.exe": EXE, "LICENSE": ROOT / "LICENSE",
                  "THIRD_PARTY_NOTICES.md": ROOT / "THIRD_PARTY_NOTICES.md"})
    if final and (not reviewed or warnings):
        raise ValueError("Review must be explicitly confirmed and missing license notices resolved")
    RELEASE.mkdir(exist_ok=True)
    base = f"IPurr-v{__version__}-windows-x64"
    path = RELEASE / (base + (".zip" if final else "-REVIEW.zip"))
    texts = {"README.txt": quick_start(), "BUILD_INFO.json": json_text(build), "WINDOWS_BINARY_TERMS.txt": windows_binary_terms()}
    if not final:
        texts["REVIEW_ONLY.txt"] = "Private audit candidate. Do not publish before reviewing all native dependencies and redistribution rights.\n"
    digest = write_zip(path, files, texts)
    report = report_text(build, binaries, files, warnings, digest)
    (RELEASE / "Revision_release.txt").write_text(report, encoding="utf-8")
    if final:
        (RELEASE / (path.name + ".sha256")).write_text(f"{digest}  {path.name}\n", encoding="ascii")
    return path, digest, warnings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--fetch-native", action="store_true", help="Download version-matched upstream license texts from GitHub.")
    args = parser.parse_args()
    if args.final and args.fetch_native:
        parser.error("Fetch and review native notices before finalizing.")
    if os.name != "nt":
        raise SystemExit("Run the release packer on the Windows build computer.")
    reviewed = False
    if args.final:
        print("Only continue after checking redistribution rights, all native license notices, and a clean Windows PC test.")
        reviewed = input("Type REVIEWED to confirm: ").strip() == "REVIEWED"
        if not reviewed:
            print("Cancelled.")
            return 1
    try:
        path, digest, warnings = prepare(args.final, reviewed, args.fetch_native)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError) as error:
        print(f"Release preparation failed: {error}", file=sys.stderr)
        return 1
    print(path.name)
    print(f"SHA-256: {digest}")
    if args.final:
        print("Final ZIP and checksum are ready. Keep the private review report out of GitHub.")
    else:
        print("Review candidate only. Share release/Revision_release.txt privately before publishing.")
        for warning in warnings:
            print(warning)
    return 0


if __name__ == "__main__":
    sys.exit(main())


SIGNATURE = "BY XYTSOURCE"
