import os
import struct
import subprocess
import sys

from .release_tools import ROOT, build_record, json_text, pe_architecture

DIST = ROOT / "dist"
EXE = DIST / "IPurr.exe"
BUILD_INFO = DIST / "build-info.json"


def run(command, timeout):
    subprocess.run([str(item) for item in command], cwd=ROOT, check=True, timeout=timeout)


def smoke(program, report):
    report.unlink(missing_ok=True)
    run([*program, "--self-test", report], 120)
    lines = report.read_text(encoding="utf-8").splitlines()
    if lines != ["PASS"]:
        raise RuntimeError(f"Startup verification failed: {report.name}")


def main():
    if os.name != "nt" or struct.calcsize("P") != 8 or sys.version_info[:2] != (3, 14) or sys.version_info[:3] < (3, 14, 11) or sys.version_info.releaselevel != "final":
        raise SystemExit("IPurr requires Windows with Python 3.14.11 or later 3.14 x64 for this build.")
    try:
        DIST.mkdir(exist_ok=True)
        BUILD_INFO.unlink(missing_ok=True)
        EXE.unlink(missing_ok=True)
        run([sys.executable, "-m", "pip", "check"], 60)
        run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], 300)
        smoke([sys.executable, ROOT / "IPurr.py"], ROOT / "source_startup.log")
        run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--noupx",
             "--onefile", "--windowed", "--name", "IPurr", "--icon", ROOT / "assets" / "IPurr.ico",
             "--manifest", ROOT / "ipurr.manifest", "--version-file", ROOT / "scripts" / "version_info.txt",
             "--add-data", str(ROOT / "assets") + ";assets", ROOT / "IPurr.py"], 900)
        if pe_architecture(EXE) != "x64":
            raise RuntimeError("Unexpected executable architecture")
        smoke([EXE], ROOT / "frozen_startup.log")
        BUILD_INFO.write_text(json_text(build_record(EXE)), encoding="utf-8")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        for path in (BUILD_INFO, EXE):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        print(f"Build verification failed: {error}", file=sys.stderr)
        return 1
    print("Build and startup verified: dist/IPurr.exe")
    print("Run scripts/package.bat for the licensing review candidate.")
    return 0


if __name__ == "__main__":
    sys.exit(main())


SIGNATURE = "BY XYTSOURCE"
