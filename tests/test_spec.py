from qr_art import core, spec

def lines(text, mode="standard", v=5, ecl="M"):
    return "\n".join(spec.describe(core.standard(text, v, core.ECL[ecl], 3), text, ecl, mode))

def test_japanese_spec():
    s = lines("QR 123 テスト")
    for part in ("モデル2", "バージョン: 5(37×37", "レベル: M", "マスクパターン: 3", "英数字(Alphanumeric) 7文字",
                 "バイト(Byte) 9バイト", "ECI 26", "規格どおり"):
        assert part in s

def test_numeric_and_art():
    s = lines("0123456789", "art")
    assert "数字(Numeric) 10文字" in s and "ASCII" in s and "規格外" in s
