@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 (
        echo Python 3.12 x64 is required. Install it from python.org.
        goto error
    )
)
".venv\Scripts\python.exe" -c "import sys, struct; assert sys.version_info[:2] == (3,12) and struct.calcsize('P') == 8"
if errorlevel 1 (
    echo The virtual environment must use Python 3.12 x64.
    goto error
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto error
popd
exit /b 0
:error
popd
exit /b 1
