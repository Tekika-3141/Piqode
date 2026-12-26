"""生成したQRコードの仕様を、表示用の行にまとめる。"""
from . import core

def describe(qr, text, ecl, mode):
    v, n, e = qr.get_version(), qr.get_size(), core.ECL[ecl]
    Mode = core.QrSegment.Mode
    names = {Mode.NUMERIC: ("数字(Numeric)", "文字"), Mode.ALPHANUMERIC: ("英数字(Alphanumeric)", "文字"),
             Mode.BYTE: ("バイト(Byte)", "バイト"),
             Mode.KANJI: ("漢字(Kanji)", "文字")}
    parts = [f"{names[s.get_mode()][0]} {s.get_num_chars()}{names[s.get_mode()][1]}"
             for s in core.segments(text, v) if s.get_mode() in names]
    lens, necc, _ = core.layout(v, e)
    used, capacity = core.used_bits(text, v), sum(lens) * 8
    percent = dict(L=7, M=15, Q=25, H=30)[ecl]
    encoding = "漢字モード(Shift_JIS)" if isinstance(text, core.Kanji) else "ASCII(ECI指定なし)" if text.isascii() else "UTF-8(ECI 26で指定)"
    padding = "規格どおり(236/17の繰り返し)" if mode == "standard" else "規格外(画像に合わせた値)"
    return [
        "形式: 通常のQRコード(モデル2)",
        f"バージョン: {v}({n}×{n}モジュール)",
        f"誤り訂正レベル: {ecl}(約{percent}%まで復元)",
        f"マスクパターン: {qr.get_mask()}",
        "データモード: " + " + ".join(parts),
        f"文字コード: {encoding}",
        f"データ量: {used} / {capacity}ビット({used / capacity:.1%})",
        f"ブロック構成: {len(lens)}ブロック、データ{sum(lens)} + 誤り訂正{necc * len(lens)}コード語",
        f"埋め草: {padding}",
    ]
