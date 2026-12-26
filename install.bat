@echo off
chcp 932 >nul
rem 初回のインストール。フォルダ名に ( ) があっても動くように、かっこのブロックは使わない
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" goto create
"%PY%" -c "pass" >nul 2>&1
if not errorlevel 1 goto install
echo 壊れた実行環境を作り直します...
rmdir /s /q .venv
:create
set "BASE=py -3.14"
%BASE% -c "pass" >nul 2>&1
if not errorlevel 1 goto make
set "BASE=py -3"
%BASE% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1
if not errorlevel 1 goto make
set "BASE=python"
%BASE% -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>&1
if errorlevel 1 goto nopython
:make
echo [1/2] 専用の実行環境を作成しています...
%BASE% -m venv .venv
if errorlevel 1 goto failed
:install
echo [2/2] ライブラリをインストールしています(初回は数分かかります)...
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
echo.
echo インストールが完了しました。run.bat で起動できます。
if not "%~1"=="nopause" pause
exit /b 0
:nopython
echo Python 3.12 以降が見つかりません。Python をインストールしてから、もう一度実行してください。
pause
exit /b 1
:failed
echo インストールに失敗しました。上のメッセージとインターネット接続を確認してください。
pause
exit /b 1
