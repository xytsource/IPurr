@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
call "%CD%\scripts\setup.bat"
if errorlevel 1 goto error
".venv314\Scripts\python.exe" IPurr.py %*
if errorlevel 1 goto error
popd
exit /b 0
:error
echo IPurr could not start.
popd
pause
exit /b 1
