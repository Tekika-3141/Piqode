# デコーダー調査

生ログや集計JSON(results/ のファイル)は、リポジトリには含めていません。調査用のスクリプトとパッチ(tools/research/)も同様です。

## OpenCV復号失敗の調査 (2026-12-23)

### 結論
**第3段階で更新**: 下表のB・C・Dは13節の分類に置き換わった(現在、28件すべて失敗地点を特定)。

行列テストの失敗28件は、生成した行列の誤りではなくOpenCV側の読み取り工程で起きている。

| 分類 | 件数 | 根拠の強さ |
|---|---|---|
| A. 内蔵デコーダーのECI処理の不具合(日本語v3) | 8 | 特定(ソース確認、予測と実測が一致) |
| B. 検出失敗(位置の特定) | 14 | 工程は特定。データ部の模様が妨げる。アルゴリズム内のどの処理かは未特定 |
| C. 検出後の画像サンプリングと推定 | 5 | 別の画像条件か正確な四隅なら同じ行列を復号できる。内部の処理は未特定 |
| D. 原因未特定(art-40-L-ja) | 1 | 試した条件では復号できない |

生成側を「無罪」とする根拠: ZXing 80/80、ZBar 80/80、OpenCV失敗28件もZBarはすべて一致。
standardは数字列で全40版がsegnoと行列一致(既存テスト)。ただし80条件の文字列そのものはsegnoと
分割・埋め草が異なるため行列一致は0件で、同一行列の比較は数字列に限る。ISO/IEC 18004原文との照合は未実施。

### 1. 調査環境
Ubuntu 24.04 / Python 3.12.3 / zxing-cpp 3.2.2 / segno 1.6.6 / qrcodegen 1.8.0 / pyzbar 0.1.9 + libzbar0。
修正前テストは opencv-python-headless 5.0.0.93、NumPy 2.5.5 で、263件中235成功・28失敗、90.45秒、スキップ0。
失敗名は results/baseline_failures.txt。

### 2. OpenCVのバージョン比較(同じPNG 80枚)
| 版 | 成功 | 検出成功 | 内部例外 | NumPy |
|---|---|---|---|---|
| 4.8.1.78 | 56 | 62 | 0 | 1.26.4 |
| 4.10.0.84 / 4.11.0.86 / 4.12.0.88 | 52 | 66 | 8 | 2.2.6 |
| 4.13.0.92 | 52 | 66 | 8 | 2.5.4 |
| 5.0.0.93 | 52 | 66 | 8 | 2.5.5 |
| 5.1.0.95 | 52 | 66 | 0(ログ出力して空を返す) | 2.5.4 |

4.10〜5.1は失敗する条件が同一。4.9と4.14は未実施。4.8.1はNumPy 2では読み込めない。
4.8.1のソースはQuircを呼び(HAVE_QUIRC)、日本語v3の8件を読める。一方で別の4件が失敗するため、
版を戻しても解決にはならない。`QRCodeDetectorAruco` の成功数は各版の `detectAndDecode` を超える場合もあるが
(4.8.1で74)、4.10以降は改善しない。

### 3. 再現条件
tests/test_qr.py の行列と同じ: standard/art × v3,10,20,30,40 × L,M,Q,H × 日本語/ASCII、
1マス8px、余白4。artはマスク2。

### 4. 検出と復号の分離(5.x)
成功52 / 検出失敗14 / 検出成功・復号失敗14。
四隅の正解値を `decode()` に与えると66件成功。14件の検出失敗のうち13件はこれで復号できる
(例外は art-40-L-ascii)。

#### A. ECI不具合
`modules/objdetect/src/qrcode_encoder.cpp` の `decodeECI()` は `decodeSymbols()` を再帰呼び出しする。
内側が終端子を読んで戻った後、外側のループがさらに4bitを読む。
- 終端後の整列ゼロが4bit以上、または容量末尾: 停止して成功
- それ以外: 埋め草をモード指示子と解釈して失敗(0xEC → mode 14)

この条件式(`opencv_eci_bug_expected`)と5.0.0.93の実測は、standard・誤り訂正Lの784件
(v2,3,4,10,27、成功509・失敗275)で一致した。取得時点の5.0.0タグと5.xブランチの両方に同じ構造がある。
非ASCIIでも整列によって成功するため、v10以上の日本語テストは通っていた。
artは埋め草が可変なので、この条件式の対象外。
追記: 4.xでは [PR #30773](https://github.com/opencv/opencv/pull/30773)(2026-12-23)で修正済み。未リリースで、5.xには未反映。
修正前後のビルド比較は このファイルの後半。

#### B. 検出失敗
14件すべて、データ領域を消して位置検出パターンと余白だけにすると検出できる。

#### C / D
- art-20-L(2件)、art-30-L(2件): 正しい四隅でも8pxでは失敗、5〜7pxでは成功
- art-30-M-ascii: 推定四隅の1pxの誤差で失敗、正解値なら成功
- art-40-L-ja: 2〜12pxで正解の四隅を与えても失敗(D)
- art-40-L-ascii: 検出失敗(Bに計上)に加え、正解の四隅でも失敗

### 5. レンダリング条件(失敗28件のうち成功した数、5.0.0.93)
| scale(余白4) | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 12 | 16 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 成功 | 0 | 0 | 2 | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |

余白(8px) 2/6/8/16 → 3/6/0/1件。RGB 0件、ぼかし(sigma 1.0) 1件、0.5倍縮小 2件。
余白2は規格の4未満なので参考値(レポートツールには含めない)。
単調な傾向はなく、解像度を上げれば直るわけではない。特定の値に既定を変える根拠にはしなかった。

Version別(80条件中の版ごと16件): v3=6、v10=16、v20=13、v30=9、v40=8。
v3の失敗はECIと検出で、「版が大きいほど失敗」だけでは説明できない。

### 6. 他のデコーダー
| | ZXing(zxing-cpp) | OpenCV | ZBar(pyzbar) |
|---|---|---|---|
| 80条件 | 80 | 52 | 80 |
| 全40版 standard/M 日本語 | 40 | 33 | 40 |
| 全40版 standard/M ASCII | 40 | 32 | 40 |
| PNG(Pillow経由) | 可 | 可 | 可 |
| ライセンス | Apache-2.0 | Apache-2.0 | ZBar: LGPL-2.1 / pyzbar: MIT |
| 導入 | pip | pip | pip + libzbar0(Linux) |

全40版の文字列は「QR日本」「Qr 1」のみ(tools/research/all40.py)。
pyzbarのWindows用wheelはDLL同梱とされるが、Windowsでは未確認(VC++再頒布パッケージが必要な場合がある)。
pyzbarはPyPI最新が0.1.9で、更新は活発ではないと認識している。そのため任意依存にした。

### 7. 原因の特定結果
冒頭の表のとおり。

### 8. 実施した変更
生成アルゴリズム、合否条件、ECIの仕様は変えていない。OpenCVの失敗は直っていない。
- qr_art/decoders.py: デコーダー別の診断
- gui.py: デコーダーごとの結果表示
- tools/decoder_report.py: 再現用レポート
- tests/test_decoders.py: 46件
- requirements.txt: OpenCVを5.1.0.95に固定(再現性のためで、修正ではない)

### 9. 変更後のテスト
5.1.0.95と5.0.0.93の両方で309件中281成功・28失敗。旧263件の成否は1件ずつ一致。

### 10. 未解決事項と決定
**決定**: ECI 26は維持する。ECIの省略も、終端後4bitの固定もしない。生成側で不具合を隠さない。

- B、C、Dの内部原因(位置推定とサンプリングをデバッグビルドで追う必要がある)
- A は修正を含むOpenCVのリリース待ち

### 11. デコーダー別の統計(行列80条件、Linux)
| | 検出 | 復号 | 一致 | 内部例外 | 平均ms | 最大ms |
|---|---|---|---|---|---|---|
| ZXing | 80 | 80 | 80 | 0 | 18 | 60 |
| OpenCV 5.1.0 | 66 | 52 | 52 | 0 | 51 | 245 |
| ZBar | 80 | 80 | 80 | 0 | 23 | 181 |

ZXingとZBarは検出と復号を分離できない。OpenCV 5.1は内部の失敗を例外にせずログに出すので、例外数0は正常を意味しない。
時間は1回だけの計測。元データは results/stage2/report2.json と .csv。

### 12. 別に見つかった不具合
ECIがなく、英数字の後にUTF-8バイトが続くQRは、OpenCVが空文字を返す(4.x 252f66bでも同じ)。
このアプリはECIを付けるので影響しない。詳細と投稿文案は このファイルの後半。

### 13. 残り20件の追加調査(第3段階, 2026-12-23)
方法: OpenCV 4.x(252f66b、ECI修正済み)をLinuxでビルドし、失敗地点の出力と実験用の切替を追加した
(tools/research/opencv_252f66b_trace_experiment.patch、trace_residual.py、analyze_residual.py)。
計装版の素の状態は60/80で、残る20件は5.1.0の失敗からECIの8件を除いたもの。同じPNG相当の画像(8px、余白4)を使用。

#### 分類(28件)
| 原因 | 件数 | 確からしさ |
|---|---|---|
| ECI後の埋め草を読む(上流で修正済み) | 8 | 確定 |
| 復号前の適応的二値化で黒ベタが白抜け | 6 | 反実験で確認 |
| 正しい位置検出を破棄して512px再探索し失敗 | 5 | 反実験で確認 |
| データ部の偽候補で位置検出パターンの判定が棄却 | 9 | 失敗地点はログで確認。修正方法は未検証 |

art-40-L-asciiは検出(2番目)と復号(1番目)の両方に該当し、表では検出に数えた。
個別の条件・誤りブロック数・各切替の成否は results/stage3/opencv_residual20.json。

#### 復号の6件
art-20-L(日/英)、art-30-L(日/英)、art-30-M-ascii、art-40-L-ja。
- 誤ったマスはほぼ「黒を白と読む」方向(例: art-20-L-ja は192マス全部)
- 最も悪いRSブロックの誤り数が訂正能力を超える(例: 22 > 14)
- 原因: `QRDecode::init` の `adaptiveThreshold(…, 83, 2)`。窓より広い一様な黒は「局所平均より明るい」と判定され白になる
- 反実験: 大域閾値(Otsu)に替えると6件すべて成功、60→66、壊れた件数0。正解の四隅指定も74→80

#### 検出の5件
standard-30-H-ja、art-40-L-ascii、art-40-M-ja、art-40-M-ascii、art-40-Q-ascii。
- フル解像度で3点を正しい座標に検出した後、三角形が画像の20%を超えるため `localization()` が結果を破棄し、
  512pxに縮小して再探索する。そこで縦方向の候補がない、または3点にならず失敗
- 反実験: 再探索が失敗する場合は元の3点を使うと、5件が検出可能になり、壊れた件数0
  (復号まで成功するのは4件。art-40-L-asciiは二値化の変更も必要)
- 単に縮小を無効にすると5件直るが別の4件が壊れる(解像度の問題ではなく破棄の仕方の問題)

両方の切替を入れると71/80。

#### 検出の9件
standard 20-H-ascii、30-L-ja、30-M-ja、30-Q-ascii、40-M-ascii、art 3-L-ascii、3-M-ascii、40-H-ja、40-H-ascii。
データ部の模様が1:1:3:1:1の縦方向検査を多数通過し(最大1000件超)、`separateVerticalLines()` の
「3群にまとまるか」の判定(ratio < 1)がどの許容値でも満たされない。前回の「データ部を消すと検出できる」と一致する。
art-40-Hの2件は縮小再探索でも3点にならない。

#### 棄却した仮説
- サンプリングの閾値が「画像全体の白の割合」: 0.5に替えても1件しか直らない
- 512px化そのもの: 上記のとおり差し引き+1
- 位置合わせパターンの利用: 無効にすると悪化(59/80)

#### 限界
80枚の画像だけの結果。OpenCV自体のテストは実行していない。Otsuは照明むらのある写真で不利になり得るため、
上流向けの修正案ではなく原因確認の手段。生成側は変更していない。

---

## OpenCVへの報告 (2026-12-23調査)

**状態: 何も投稿していない。投稿は利用者の確認後。**

### 1. 結論
| 不具合 | 上流の状況 | 推奨 |
|---|---|---|
| ECIの後の埋め草を読み続ける | 4.xでは [PR #30773](https://github.com/opencv/opencv/pull/30773) (コミット252f66b、2026-12-23)で修正済み。未リリース。5.x(5afe0d5)は未反映 | 新規Issueは出さない |
| ECIなし混合モードで非ASCIIが空になる | 検索した範囲で既報なし | 投稿するなら下の文案 |

### 2. 調査した既存Issue・PR
GitHub APIで decodeECI / ECI QRCodeDetector / QR ECI UTF-8 decode / QR terminator decode / decodeSymbols などを検索
(opencv/opencv。decodeECIはopencv_contribも)。APIの回数制限があり、コメント欄全体は読んでいない。

| 番号 | 内容 | 関係 |
|---|---|---|
| PR #30773 (マージ) | 途切れたビット列で例外を出さない。ECI後に埋め草を読む問題と、ECI前の文字列が消える問題も修正 | 本件を修正 |
| Issue #30110 / PR #30123 (マージ、5.1) | 未対応モードで例外 → ログを出して失敗扱い | 5.1で例外が出なくなった理由と整合。原因は直さない |
| PR #24426 (4.12) | ECIとバイト列取得API | 周辺 |
| PR #24350 | 非UTF-8の返し方 | 周辺 |

### 3. ECI不具合の実測
ソース上の原因: `decodeECI()` が `decodeSymbols()` を再帰呼び出しし、戻った後も外側のループが読み続ける。
修正は外側を `return decodeECI(result);` にし、`result` の初期化をやめたもの。

4.xの修正直前(1d7acd3)と修正(252f66b)をLinuxでビルドして比較した(モジュールは calib3d, core, features2d, flann, imgproc, objdetect)。
- 最小再現: 修正前は Standard V3 ECI と Art V3 ECI が失敗、修正後は成功
- 行列80条件: 52 → 60。直った8件は日本語V3だけで、新たな失敗は0件
- 整列の予測テスト784件: 修正後はすべて成功

#### 最小再現コード
`tools/opencv_repro/repro.py` (OpenCVとNumPyだけで実行可。行列の生成側は `make_matrices.py`)。
全ケース同じ文字列 `QR 123 テスト`、誤り訂正L。
- Standard: 埋め草は規格の236/17。OpenCVへの報告に使えるのはこちら
- Art: 埋め草が画像依存で規格外。製品での影響を示す参考
- ECIなし: 診断比較用のみ。製品はECIを省略しない

環境: Ubuntu 24.04、Python 3.12.3、NumPy 2.5.5、OpenCV 4.10.0〜5.1.0(pip)と上記ビルド。
比較: ZXing(zxing-cpp 3.2.2)とZBarは全ケース成功。
結果は docs/results/stage2/repro_*.txt。

### 4. 投稿文案(混合モードの件)
投稿前に、GitHubのIssue欄でもう一度検索すること。

---

**Title:** QRCodeDetector returns an empty string for non-ECI QR codes when an alphanumeric segment precedes UTF-8 bytes

**System information**
- OpenCV: 4.x at 252f66b (built from source), 5.1.0 (pip opencv-python-headless)
- OS: Ubuntu 24.04, Python 3.12.3, NumPy 2.5.5

**Description**
A symbol without an ECI designator holds an alphanumeric segment (`QR 123 `) followed by a byte segment with UTF-8
Japanese text. The code is detected, but the decoded string is empty.
The same text stored as a single byte segment decodes correctly.

**Probable cause (from reading the source)**
The post-processing in `qrcode.cpp` chooses the conversion by the mode of the *first* segment (`mode`).
For `MODE_ALPHANUMERIC` the whole payload must pass `checkASCIIcompatible()`, so the later non-ASCII bytes make it
return false. This is an inference: I did not step through it in a debugger.

**Expected:** `QR 123 テスト` (as for a byte-only symbol). Note that UTF-8 without ECI is a de facto convention,
not the default interpretation defined by the standard.
**Actual:** `''`

**Other decoders:** ZXing-C++ and ZBar decode this symbol to the expected text.

**Steps to reproduce**
```python
import cv2
import numpy as np

## Version 3-L, no ECI: alphanumeric "QR 123 " followed by a byte segment with UTF-8 Japanese text
ROWS = ("1fc9997f 10477741 175ddd5d 174eee5d 1744445d 10488841 1fd5557f 1ddd00 "
        "1df666c4 12366630 6f888a9 7a222f3 1611140 1a0bbb63 3f37714 e25ddb2 "
        "1b566666 2966668 15d88806 f0e229f 11fd11fc 17bb16 1fd77552 "
        "1059dd19 175e67f9 174e67fe 17548a75 105222ab 1fd51149").split()
m = np.array([[int(c) for c in f"{int(r, 16):029b}"] for r in ROWS], np.uint8)
img = ((1 - np.pad(m, 4)) * 255).astype(np.uint8).repeat(8, 0).repeat(8, 1)

data, points, _ = cv2.QRCodeDetector().detectAndDecode(img)
print(cv2.__version__, "detected:", points is not None, "data:", repr(data))
```
Output: `detected: True data: ''`

---

### 5. このアプリへの影響
混合モードの件は影響なし(非ASCIIには必ずECI 26を付けるため)。
ECIの件は、修正を含むリリースが出るまで残る。出たら requirements.txt の版を上げて
`python tools/opencv_repro/repro.py` と全テストを実行し、tests/test_decoders.py の再現テストを見直す。

### 6. 追加の投稿候補(第3段階、未投稿)
`tools/opencv_repro/repro_residual.py` (OpenCVとNumPyのみ)。4.13.0と5.1.0で再現を確認。
GitHub APIで3通りの語句を検索して該当なし(網羅的ではない。投稿前に再検索する)。

#### 案A
**Title:** QRCodeDetector::decode fails on large solid dark regions (adaptive threshold with 83 px block)

**Body:** A spec-sized symbol (Version 20-L; data chosen so that large areas are uniformly dark) cannot be decoded at
8 px/module even when exact corners are passed, but decodes at 5 px/module. `QRDecode::init` binarizes with
`adaptiveThreshold(..., ADAPTIVE_THRESH_GAUSSIAN_C, THRESH_BINARY, 83, 2)`; uniform dark areas wider than the block
turn white. In an instrumented build of 4.x (252f66b) the wrong modules were dark-read-as-light, and replacing this
step with Otsu fixed all 6 such cases among 80 test images (Otsu is a diagnostic, not a proposed fix).
Note: the padding codewords of these symbols are non-standard (image-dependent); the structure is otherwise valid and
ZXing-C++ and ZBar decode them.

#### 案B
**Title:** QRCodeDetector::detect discards correct full-resolution finder points and fails after downscaling to 512 px

**Body:** For images with a short side above 512 px, when the finder triangle covers more than 20% of the image,
`QRDetect::localization()` drops the points found at full resolution and searches again on the downscaled image.
If that second search fails, detection fails although the first result was correct (checked against ground truth).
The attached Version 30-H symbol uses standard encoding and padding. Keeping the first result when the retry fails
fixed detection for 5 of 80 test images with no regressions in that set (4.x 252f66b).

再現コードの画像は本アプリの生成物。投稿する場合は内容(文字列)を確認すること。
