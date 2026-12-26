# テスト

## 自動テスト
`python -m pytest`(2分くらい)。時間制限がある環境では `tests/test_qr.py` とそれ以外に分けて実行します。

OpenCVの読み取り28件は、OpenCV側の不具合として `xfail`(失敗するはず)扱いです。成功するようになるとテストが落ちるので、そのときは一覧から外します([一覧](results/known_failures.txt)、[原因](DECODER.md))。テスト条件は緩めません。
直近はLinux(Python 3.12.3)で、`test_qr.py` が235成功・28失敗、それ以外が146成功・6スキップでした。

- `tests/test_decoders.py` は固定版OpenCVの不具合も再現します。版を上げて失敗したら、直った可能性があります。
- `test_qr.py` の `test_mixed` は、実質ZXingだけの確認です。
- レポート: `python tools/decoder_report.py -o report.json --csv report.csv`
- ZBarも比べるなら `pip install -r requirements-diagnostics.txt`(Linuxは libzbar0、WindowsはVisual C++ 2013再頒布可能パッケージも必要)

## Windowsの確認
`pwsh -ExecutionPolicy Bypass -File tools\\windows_check.ps1 -Diagnostics`

結果は `check_results` に出ます。ログにはユーザー名を含むパスが残ることがあるので、人に送る前に確認してください。
v0.1.7はWindows 11 / Python 3.14.4 / 拡大率125%で、自動確認・手動確認・スマホ読取まで通っています。それ以降の変更はWindowsでは未確認です。

## 手で確認すること
- IMEでの日本語入力、日本語名のファイルを開く・保存する
- ドラッグ&ドロップ、貼り付け、下絵のドラッグとホイール
- 高DPI、ウィンドウの縮小と最大化
- 生成のキャンセルと再実行

## スマホでの読み取り
`python tools/make_phone_samples.py` でサンプル6種と記録表ができます。PCの画面に100%以上で表示して読み、内容が一字一句合うか確認します。
大きな黒ベタ、v30などの大きいサイズ、印刷(一辺3〜5cm)も試しておくと安心です。
