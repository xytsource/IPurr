from pathlib import Path
import sys

root = Path(SPECPATH).resolve().parent
sys.path.insert(0, str(root))

from scripts.release_tools import exclude_external_runtime

analysis = Analysis(
    [str(root / "IPurr.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[(str(root / "assets"), "assets")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
analysis.binaries = exclude_external_runtime(analysis.binaries)
analysis.datas = exclude_external_runtime(analysis.datas)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="IPurr",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    icon=str(root / "assets" / "IPurr.ico"),
    manifest=str(root / "ipurr.manifest"),
    version=str(root / "scripts" / "version_info.txt"),
)

SIGNATURE = "BY XYTSOURCE"
