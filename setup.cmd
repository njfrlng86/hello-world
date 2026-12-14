@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || goto failure
)
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32" || goto failure
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || goto failure
".venv\Scripts\python.exe" -c "import win32print, PIL, PySide6.QtWidgets, PySide6.QtSvg" || goto failure
echo Setup complete. Open launch.cmd to start.
pause
exit /b 0
:failure
echo Setup failed. Check Python 3.12 x64, network access and the error above.
pause
exit /b 1
