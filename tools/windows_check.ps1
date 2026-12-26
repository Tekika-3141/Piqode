# Windows確認一式。プロジェクトのルートで: pwsh -ExecutionPolicy Bypass -File tools\windows_check.ps1 [-Diagnostics]
param([string]$Python = "3.14", [switch]$Diagnostics)
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $false
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYTHONUTF8 = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8  # 日本語Windowsでのログ文字化けを防ぐ
$env:OPENCV_LOG_LEVEL = "SILENT"
$out = "check_results"
New-Item -ItemType Directory -Force $out | Out-Null

if (-not (Test-Path ".venv")) {
    if (Get-Command py -ErrorAction SilentlyContinue) { py "-$Python" -m venv .venv } else { python -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw "venvの作成に失敗しました" }
}
$exe = if ($IsWindows) { ".venv\Scripts\python.exe" } else { ".venv/bin/python" }
$req = if ($Diagnostics) { "requirements-diagnostics.txt" } else { "requirements.txt" }
Write-Host "[1/5] ライブラリを確認しています..."
& $exe -m pip install -q -r $req
if ($LASTEXITCODE -ne 0) { throw "依存ライブラリのインストールに失敗しました" }
& $exe --version | Tee-Object "$out/environment.txt"
& $exe -m pip freeze | Add-Content "$out/environment.txt"

Write-Host "[2/5] GUIを自動操作します(ウィンドウに触らないでください)..."
& $exe tools/windows_check.py -o "$out/windows_check_report.json" 2>&1 | Tee-Object "$out/gui_check.log"
$gui = $LASTEXITCODE
Write-Host "[3/5] テストを実行します(数分かかります。終わるまで閉じないでください)..."
& $exe -m pytest -q -p no:cacheprovider --junitxml "$out/pytest.xml" 2>&1 | Tee-Object "$out/pytest.log"
$tests = $LASTEXITCODE
Write-Host "[4/5] 実機確認用サンプルを生成しています..."
& $exe tools/make_phone_samples.py -o "$out/phone_samples"
$samples = $LASTEXITCODE

Write-Host "[5/5] 結果をまとめています..."
& $exe tools/check_summary.py "$out" | Tee-Object "$out/summary.txt"
& $exe -c "import shutil,sys; shutil.make_archive(sys.argv[1], 'zip', sys.argv[1])" $out

Write-Host "===== すべて完了しました ====="
Write-Host "GUI確認=$gui  pytest=$tests (OpenCVの既知の失敗があると1)  実機サンプル=$samples"
Write-Host "結果は $out.zip にまとめました(中身は $out フォルダ)"
