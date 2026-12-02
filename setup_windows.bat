@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python -m venv .venv
) else (
  py -3 -m venv .venv
)
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements-optional.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe setup_voice.py
if errorlevel 1 goto failed
echo Voice and document tools are ready. Run start_windows.bat.
pause
exit /b 0
:failed
echo Setup stopped. Check the message above, then rerun setup.
pause
exit /b 1
