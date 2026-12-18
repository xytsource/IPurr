@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
call "%CD%\scripts\setup.bat"
if errorlevel 1 goto error
".venv314\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 goto error
echo.
echo Automated checks completed. Review any skipped tests and docs\QA.md.
popd
pause
exit /b 0
:error
echo Test run failed. Review the output.
popd
pause
exit /b 1
