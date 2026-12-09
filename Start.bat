@echo off
cd /d "%~dp0"
where pyw >nul 2>&1
if not errorlevel 1 (
 start "" pyw -3 "%~dp0compare.py"
 exit /b
)
where pythonw >nul 2>&1
if not errorlevel 1 (
 start "" pythonw "%~dp0compare.py"
 exit /b
)
python compare.py
if errorlevel 1 pause
