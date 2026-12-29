@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "OPEN=--open"
if defined WB_NO_OPEN set "OPEN="

where pyw >nul 2>nul
if not errorlevel 1 (
  start "" pyw -3 -X utf8 "core\app.py" %OPEN%
  exit /b 0
)

where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw -X utf8 "core\app.py" %OPEN%
  exit /b 0
)

for /d %%D in ("%LOCALAPPDATA%\DoubaoWork\User Data\sandbox_runtime\bases\*") do (
  if exist "%%D\python\pythonw.exe" (
    start "" "%%D\python\pythonw.exe" -X utf8 "core\app.py" %OPEN%
    exit /b 0
  )
)

where py >nul 2>nul
if not errorlevel 1 (
  start "" /min py -3 -X utf8 "core\app.py" %OPEN%
  exit /b 0
)

where python >nul 2>nul
if not errorlevel 1 (
  start "" /min python -X utf8 "core\app.py" %OPEN%
  exit /b 0
)

echo 没有找到可用的 Python 3，请先安装 Python 3.10 或更高版本，再双击本脚本。
pause