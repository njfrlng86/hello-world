@echo off
setlocal
cd /d "%~dp0"
title Fundy Live View diagnostic
set "report=%TEMP%\Fundy-Live-Results.txt"
echo Checking Live View. Keep digiCamControl Live View open and move your hand.
echo Report: "%report%"
> "%report%" echo Fundy Live View diagnostic - %date% %time%
if errorlevel 1 goto write_error
if exist ".venv\Scripts\python.exe" goto local_python
py -3.12 -u check_live.py >> "%report%" 2>&1
goto finish
:local_python
".venv\Scripts\python.exe" -u check_live.py >> "%report%" 2>&1
:finish
if errorlevel 1 echo Diagnostic could not finish. See the error above. >> "%report%"
type "%report%"
start "" "%SystemRoot%\System32\notepad.exe" "%report%"
pause
exit /b
:write_error
echo Cannot write the report. Showing results here instead.
py -3.12 -u check_live.py
pause
