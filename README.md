<img src="assets/piqode.png" alt="" width="96">

# Piqode(ピコード)

*Python + picture + code* の造語です。Pythonで作る「絵のコード」という意味を込めています。

URLや文章はそのままに、QRコードの模様を好きな画像に寄せられるアプリです。画面でもコマンドライン(CLI)でも使えます。

![画面の例](docs/screenshot.png)

## 主な機能
- 画像に似せたQRコードの生成と、ZXing・OpenCVによる読み取り確認
- ドラッグ&ドロップ、貼り付け、下絵を見ながらの切り抜き調整
- PNG / SVG / PDF / JPEG / WebP / TIFF / BMP で保存、印刷サイズの指定
- 設定の保存と読み込み(JSON)

## ダウンロード
Pythonを入れずに使うなら、こちらからどうぞ。

| OS | ファイル | 起動 |
|---|---|---|
| Windows | [Piqode-windows.zip](../../releases/latest/download/Piqode-windows.zip) | `Piqode.exe`(CLIは `piqode-cli.exe`) |
| Linux (x86_64) | [Piqode-linux.tar.gz](../../releases/latest/download/Piqode-linux.tar.gz) | `./Piqode`(CLIは `./piqode-cli`) |
| macOS (Apple Silicon) | [Piqode-macos-arm64.tar.gz](../../releases/latest/download/Piqode-macos-arm64.tar.gz) | `./Piqode`(CLIは `./piqode-cli`) |

展開したフォルダの `_internal` は一緒に置いておいてください。実行ファイル版はRAW画像に対応していません。

- 署名していないので、WindowsやmacOSで警告が出ることがあります。
- macOSで `library load disallowed by system policy` などと出て起動しないときは、ダウンロード元がこのリポジトリのReleaseであることを確かめたうえで、展開したフォルダの隔離属性を外してください。

  ```sh
  xattr -dr com.apple.quarantine ~/Downloads/Piqode
  ```
- Linux版はUbuntu 22.04以降が目安です。`xcb` のエラーが出たら `sudo apt install libxcb-cursor0` を試してください。
- macOS版は実機で確認していません。ReleaseにないときはPython版を使ってください。

ここから下の「必要な環境」と「起動方法」は、Pythonで動かす場合の説明です。

## 必要な環境
- Python 3.12以降
- 初回インストール時のインターネット接続

| OS | 状況 |
|---|---|
| Windows 11 | Python 3.14で確認 |
| Linux | Python 3.12 / 3.14で確認 |
| macOS | 未確認 |

## 起動方法
「Code → Download ZIP」などで落として展開します。初回はライブラリを入れるので数分かかります。

### Windows
`run.bat` をダブルクリックします。インストールだけ行う場合や、入れ直す場合は `install.bat` を使います。

### Linux / macOS
```sh
sh run.sh
```
macOSでは `run.command` からも起動できます(実行権限がない場合は `chmod +x run.command`)。

### 手動でインストールする場合
```sh
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux / macOS
pip install -r requirements.txt
python gui.py
```

## 使い方(GUI)
1. 「文章・URL」に、読み取らせたい内容を入力します(改行できます)。
2. 「画像」を「開く…」で選ぶか、ウィンドウへドラッグします。`Ctrl+Shift+V` で貼り付けもできます。
画面は必要な項目だけを表示しています。明るさ、切り抜き、サイズ、色などは「詳細設定を表示」で出せます。

3. 「プレビュー」タブで見え方を調整します。切り抜きが有効なら、ドラッグで位置、ホイールで拡大を変えられます。
4. 「生成」を押します。
5. 結果を確認し、「画像を保存…」か「QRをコピー」を使います。

バージョンは初期状態では10に固定です。自動で選びたいときは「バージョンを自動選択」(CLIは `--auto`)をオンにします。画像の位置は、X座標を増やすと右、Y座標を増やすと上へ動きます。

生成後に設定を変えると保存とコピーが押せなくなるので、もう一度「生成」してください。

### モード
| モード | 内容 |
|---|---|
| 通常 (standard) | 規格どおりのQRコード。画像は模様に反映されません |
| アート (art) | 余った領域を使って画像に近づけます |
| アート(高精細) (extreme) | より多くの候補を試します。時間がかかります |

**アートと高精細アートは、埋め草データがQRコードの規格と異なります。** 読み取り機器によっては読めない可能性があります。

### うまく作るコツ
- 白黒がはっきりした、形の単純な画像が向いています。
- バージョン(マス数)を大きくすると細かく表現できますが、読み取りにくくなります。
- 前景色は濃く、背景色は明るくにしてください。
- **配ったり印刷したりする前に、実際のスマホで読めるか必ず確認してください。**

## 文字や記号を描画する
「文字を描画」の「文字」に入れた文字は、QRの白黒マスで描かれます。読み取って出てくる内容には含まれません(内容は「文章・URL」のほうです)。

- 画像なしで文字だけでも作れます。画像と一緒なら、白い縁を付けて重ねます。画像を指定したまま使わないときは「背景に画像を使用」を外します。
- モードは「アート」か「アート(高精細)」を選んでください。
- 短いほどくっきり出ます。長い文章は改行して、バージョンを上げると読みやすくなります。
- 絵文字には対応していません。
- フォントの「標準」は、Windowsではメイリオです。線の太いフォントほど読みやすくなります。
- 四隅などの決まった模様は文字に重なるので、気になる場合は大きさや位置を調整してください。

```sh
python cli.py "https://example.com" --art-text "猫" -o neko.png
```

## 使い方(CLI)
CLIはターミナルから使います。実行ファイル版は、展開したフォルダを右クリックして「ターミナルで開く」を選び、`.\piqode-cli.exe`(Linux / macOSは `./piqode-cli`)に続けて指定します。

インストール後の実行環境で使います。

```sh
# Windows
.venv\Scripts\python cli.py "https://example.com" -i photo.jpg -o qr.png
# Linux / macOS
.venv-unix/bin/python cli.py "https://example.com" -i photo.jpg -o qr.png
```
手動でインストールした場合は、有効化した環境で `python cli.py ...` を実行します。

| 指定 | 内容 |
|---|---|
| `-o` | 保存先(必須) |
| `-i` | 画像ファイル(artとextremeでは必須) |
| `-p` | 設定JSON(他の指定が優先) |
| `-q` | 進捗と仕様を表示しない |
| `--mode standard/art/extreme` | モード |
| `--version 10` | バージョンを指定(初期値は10) |
| `--print-mm 30` | 一辺30mmで保存(BMPとWebPは実寸が残らない場合があります) |

文章に `-` を指定すると標準入力から読みます。全項目は `cli.py --help` で確認できます。

### 追加の設定
| 画面 | CLI | 内容 |
|---|---|---|
| 使用範囲 | `--region x,y,幅,高さ`(0〜1) | 画像の一部だけを好きな形で使います。画面では「範囲を選択…」で選べます |
| アンチエイリアス | `--antialias` | 下絵の輪郭のギザつきを抑えます。画像によって向き不向きがあります |
| 漢字モード | `--kanji` | 「文章・URL」に入れた日本語を少ないデータ量で格納します(絵の見た目を作る機能ではありません)。絵文字などが混じる文章は、自動でUTF-8になります。読めないアプリもあるので実機で確認してください |

生成結果には、下絵との構造の近さ(SSIM、1に近いほど似ている)も出ます。

## 対応する入力画像
PNG、JPEG(MPO含む)、BMP、WebP、GIF、TIFF、ICO、TGA、PPM系、PSD、AVIF、HEIC / HEIF。
SVGにも対応しています。RAW(DNG、CR2、CR3、NEF、ARWなど)は `pip install -r requirements-raw.txt` を入れると使えます。
アニメーション画像は最初の1枚を使います。

## エラーへの対応

### 起動・インストール
| 症状 | 対応 |
|---|---|
| Python 3.12 以降が見つかりません | Pythonを入れて、もう一度実行します |
| インストールに失敗しました | ネット接続を確認し、表示されたpipのメッセージを読みます |
| 実行環境を作れません (Debian/Ubuntu) | `sudo apt install python3-venv` |
| `xcb` 関連のエラー (Linux) | `sudo apt install libxcb-cursor0 libgl1 libegl1` |
| 起動しない、ライブラリがないと出る | `install.bat` / `install.sh` を再実行します。直らなければ `.venv`(UNIX系は `.venv-unix`)を削除してやり直します |

Windowsで `run.bat` を押しても何も表示されない場合は、コマンドプロンプトで `.venv\Scripts\python gui.py` を実行するとエラーを確認できます。

### QRを作るとき・保存するときのエラーと対処
| メッセージ | 対応 |
|---|---|
| 文章が空です | 文章・URLを入力します |
| 画像を指定してください | 画像を選ぶか、標準モードにします |
| どのバージョンにも入りきりません / 文字数が上限を超えています | 文章を短くするか、誤り訂正レベルを下げます |
| このバージョン/誤り訂正レベルには入りきりません | バージョンを上げるか、誤り訂正レベルを下げます |
| vN には入りません。vM以上にするか… | バージョンをM以上にするか、「バージョンを自動選択」をオンにします |
| 読み取れる候補がありません | 明暗差の大きい配色にする、バージョンを変える、画像を単純にする |
| 前景色と背景色が同じです | 違う色を指定します |
| 非対応の形式です / 画像を読み込めません | PNGかJPEGに変換します。ファイルの場所と破損も確認します |
| 保存できない形式です | 拡張子を対応形式にします |
| 明暗差が小さい、白黒が反転 (警告) | 濃い模様と明るい背景にします |

### 生成はできたがスマートフォンで読めない
表示を大きくする、余白を削らない、色を黒と白にする、バージョンを下げる、標準モードにする、の順に試してください。

解決しない場合は、OS、Pythonのバージョン、エラーの全文、操作手順を添えてIssueを立ててください。添付する前に、URLや画像に個人情報がないか見ておいてください。

## データの扱い
生成は自分のPCの中で完結します。貼り付けた画像は、ホームフォルダの `.piqode` に残ります。いらなくなったら消してOKです。設定JSONには入力した文章と画像のパスが含まれます。

## 使用ライブラリ
| ライブラリ | 用途 | ライセンス |
|---|---|---|
| [PySide6-Essentials](https://pypi.org/project/PySide6-Essentials/) | GUI | LGPL-3.0 / GPL |
| [qrcodegen](https://pypi.org/project/qrcodegen/) 1.8.0 | QRコードの構造 | MIT |
| [NumPy](https://pypi.org/project/numpy/) | 数値計算 | BSD-3-Clause ほか |
| [Pillow](https://pypi.org/project/pillow/) | 画像処理 | MIT-CMU |
| [pi-heif](https://pypi.org/project/pi-heif/) | HEIC / HEIF | BSD-3-Clause |
| [zxing-cpp](https://pypi.org/project/zxing-cpp/) | 読み取り確認 | Apache-2.0 |
| [opencv-python-headless](https://pypi.org/project/opencv-python-headless/) 5.1.0.95 | 読み取り確認 | Apache-2.0 |
| [rawpy](https://pypi.org/project/rawpy/)(任意) | RAW画像 | MIT |
| [pytest](https://pypi.org/project/pytest/)、[segno](https://pypi.org/project/segno/) | テスト | MIT / BSD |
| [pyzbar](https://pypi.org/project/pyzbar/)(任意) | 診断 | MIT |

各ライブラリの配布物には、別のライセンスの部品が同梱されている場合があります。実行ファイルなどにまとめて再配布する場合は、それぞれの条件を確認してください。

## 開発者向け
```sh
python -m pytest
```
コミット文のひな形を使う場合は、一度 `git config commit.template .gitmessage` を実行してください。

OpenCVの読み取りに関する28件の失敗は既知です([一覧](docs/results/known_failures.txt)、[解析](docs/DECODER.md))。中身の話は [README_DEV.md](README_DEV.md) にまとめています。

## ライセンス
Copyright (c) 2026 Tekika-3141

[PolyForm Noncommercial License 1.0.0](LICENSE.md) で公開しています。非営利の目的であれば、利用・改変・再配布ができます。営利目的の利用は許可していません。再配布するときは、ライセンス条文(またはそのURL)と `Required Notice:` の行を一緒に渡してください。正確な条件は [LICENSE.md](LICENSE.md) を確認してください。

営利利用を制限しているため、OSI定義の「オープンソース」ではありません。使用ライブラリには、それぞれの元のライセンスが適用されます。

---
QRコードは株式会社デンソーウェーブの登録商標です。
