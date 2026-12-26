from qr_art import engine

def test_searches_until_both_decoders_read(monkeypatch):
    calls = []
    def fake(img, text):
        calls.append(1)
        return {"ZXing": True, "OpenCV": len(calls) > 2}
    monkeypatch.setattr(engine, "validate", fake)
    monkeypatch.setattr(engine, "robustness", lambda img, text: 1.0)  # validateの呼び出し回数を数えるため
    r = engine.generate(engine.Settings(mode="standard"))
    assert all(r["checks"].values()) and r["evaluated"] == 3

def test_fixed_mask_is_kept(monkeypatch):
    monkeypatch.setattr(engine, "validate", lambda img, text: {"ZXing": True, "OpenCV": False})
    r = engine.generate(engine.Settings(mode="standard", mask=2))
    assert r["qr"].get_mask() == 2 and r["evaluated"] == 1
