@echo off
rem Viet Hoa Manager - mo giao dien quan ly (khong hien cua so lenh)
cd /d "%~dp0"
if exist "%~dp0..\.venv\Scripts\pythonw.exe" (
  start "" "%~dp0..\.venv\Scripts\pythonw.exe" "%~dp0server.py"
) else (
  start "" pythonw "%~dp0server.py"
)
