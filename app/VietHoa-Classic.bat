@echo off
rem Giao dien cu (chi cho Leaf it Alone)
cd /d "%~dp0"
if exist "%~dp0..\.venv\Scripts\pythonw.exe" (
  start "" "%~dp0..\.venv\Scripts\pythonw.exe" "%~dp0viethoa.py"
) else (
  start "" pythonw "%~dp0viethoa.py"
)
