# 設定JSONの形式(Python版・Web版共通)

UTF-8の平らなJSONオブジェクトです。

- `format`: `"piqode-project"`(改名前の `"qr-art-project"` も読み込めます)
- `format_version`: `1`(QRのサイズを表す `version` とは別)
- 省いた項目は初期値。知らない項目は無視します
- `format` がないファイルは旧形式として読みます(Python版)

| 項目 | 型 | 初期値 |
|---|---|---|
| `auto` | bool | `False` |
| `image_x` | float | `0.0` |
| `image_y` | float | `0.0` |
| `art_x` | float | `0.0` |
| `art_y` | float | `0.0` |
| `text` | str | `'https://example.com'` |
| `image` | str | `''` |
| `mode` | str | `'art'` |
| `version` | int | `10` |
| `ecl` | str | `'L'` |
| `mask` | NoneType | `None` |
| `brightness` | float | `1.0` |
| `contrast` | float | `1.0` |
| `threshold` | int | `128` |
| `invert` | bool | `False` |
| `crop` | bool | `True` |
| `zoom` | float | `1.0` |
| `edge` | float | `2.0` |
| `max_version` | int | `15` |
| `candidates` | int | `3` |
| `keep_thin` | bool | `False` |
| `scale` | int | `8` |
| `border` | int | `4` |
| `fg` | str | `'#000000'` |
| `bg` | str | `'#ffffff'` |
| `region` | str | `''` |
| `antialias` | bool | `False` |
| `kanji` | bool | `False` |
| `art_text` | str | `''` |
| `art_font` | str | `''` |
| `art_size` | float | `0.75` |
| `art_background` | bool | `True` |
| `print_mm` | float | `0.0` |

値の範囲と選択肢は `qr_art/engine.py` の `RANGES` と `CHOICES` が基準です。`mask` は null で自動です。

`image_x`/`image_y`/`art_x`/`art_y` は -1〜1 で中央が0、右と上が正です。旧形式の `dx`/`dy` は読み込み時に変換します。

## Web版で気をつけること
- `image` はPC上の絶対パスです。ブラウザからは開けないので、画像を選び直してもらいます
- `art_font` はOSのフォント名です。ない場合は標準フォントにします
