@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
if not exist ".venv314\Scripts\python.exe" (
    echo Run scripts\build.bat first.
    goto error
)
".venv314\Scripts\python.exe" -m scripts.prepare_release %*
if errorlevel 1 goto error
explorer "%CD%\release"
popd
pause
exit /b 0
:error
echo The release was not prepared.
popd
pause
exit /b 1
