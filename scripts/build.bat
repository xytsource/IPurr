@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
call "%CD%\scripts\setup.bat"
if errorlevel 1 goto error
".venv314\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-build.txt
if errorlevel 1 goto error
".venv314\Scripts\python.exe" -m scripts.build_windows
if errorlevel 1 goto error
echo.
echo Executable verified in dist\IPurr.exe.
echo Run scripts\package.bat before public distribution.
popd
pause
exit /b 0
:error
echo Build failed. Review the output and startup logs.
popd
pause
exit /b 1
