@echo off
chcp 932 >nul
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import gui" >nul 2>&1
if not errorlevel 1 goto start
echo 必要なものが不足しているため、インストールします...
call install.bat nopause
if errorlevel 1 exit /b 1
"%PY%" -c "import gui"
if errorlevel 1 goto failed
:start
start "" ".venv\Scripts\pythonw.exe" gui.py
exit /b 0
:failed
echo 起動できませんでした。上のメッセージを確認してください。
pause
exit /b 1
