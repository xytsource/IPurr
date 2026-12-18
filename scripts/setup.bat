@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
if not exist ".venv314\Scripts\python.exe" (
    py -3.14 -m venv .venv314
    if errorlevel 1 (
        echo Python 3.14.11 or later 3.14 x64 is required. Install it from python.org.
        goto error
    )
)
".venv314\Scripts\python.exe" -c "import sys, struct; assert sys.version_info[:2] == (3,14) and sys.version_info[:3] >= (3,14,11) and sys.version_info.releaselevel == 'final' and struct.calcsize('P') == 8"
if errorlevel 1 (
    echo The virtual environment must use Python 3.14.11 or later 3.14 x64.
    goto error
)
".venv314\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto error
popd
exit /b 0
:error
popd
exit /b 1
