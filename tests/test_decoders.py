"""診断層のテスト。OpenCVの成否を固定する項目は requirements.txt のOpenCV版での再現テスト。"""
import sys
from pathlib import Path
import cv2, numpy as np, pytest, segno
from qr_art import core, engine, decoders
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import decoder_report as report

cv = decoders.OpenCVDecoder()
JA, EN = report.TEXTS["ja"], report.TEXTS["ascii"]

def standard(text, v, ecl="L", mask=None): return core.standard(text, v, core.ECL[ecl], mask)

@pytest.mark.parametrize("v", [3, 10, 20, 30, 40])
@pytest.mark.parametrize("text", [JA, EN])
def test_diagnosis_agrees_with_validate(v, text):
    img = report.draw(standard(text, v, "M"))
    got = {r.name: r.match for r in decoders.diagnose(img, text)}
    assert {k: got[k] for k in ("ZXing", "OpenCV")} == engine.validate(img, text)

@pytest.mark.parametrize("v", [3, 10, 30])
def test_independent_matrix_gives_same_decode(v):
    ours = core.matrix(standard("1234567", v, "M", 2))
    other = np.array(segno.make("1234567", version=v, error="m", mask=2, mode="numeric", boost_error=False).matrix, bool)
    assert np.array_equal(ours, other)
    img = report.draw(standard("1234567", v, "M", 2))
    assert cv.read(img, "1234567").status == cv.read(img.convert("RGB"), "1234567").status

@pytest.mark.parametrize("ecl", list("LMQH"))
@pytest.mark.parametrize("v", [2, 3, 4, 10, 27])
def test_eci_bug_prediction(v, ecl):
    checked = 0
    for prefix in ["", "ab"] + ["A" * i + " " for i in range(1, 9)]:
        for k in (1, 2, 3):
            text = prefix + "あ" * k
            try: qr = standard(text, v, ecl)
            except ValueError: continue
            n, scale, q = qr.get_size(), 8, 32  # q = 余白4マス
            img = np.array(report.draw(qr, scale))
            e = q + n * scale - 1
            points = np.float32([[q, q], [e, q], [e, e], [q, e]]).reshape(1, 4, 2)  # 検出を飛ばして復号だけ見る
            try: ok = cv2.QRCodeDetector().decode(img, points)[0] == text
            except cv2.error: ok = False
            assert ok != decoders.opencv_eci_bug_expected(text, v, ecl), text
            checked += 1
    assert checked

def test_detected_but_not_decoded():
    r = cv.read(report.draw(standard(JA, 3)), JA)
    assert r.detected and not r.match and r.status in ("検出成功・内部例外", "検出成功・復号失敗")

def test_detection_failure_is_distinguished():
    qr = standard(EN, 20, "H")
    assert cv.read(report.draw(qr), EN).status == "検出失敗"
    assert cv.read(report.only_finders(qr), EN).detected

def test_internal_exception_is_recorded():
    class Broken(decoders.Decoder):
        name = "x"
        def _read(self, img, r): r.detected = True; raise RuntimeError("boom")
    r = Broken().read(None, "a")
    assert r.status == "検出成功・内部例外" and "boom" in r.error and not r.match

def test_mismatch_is_distinguished():
    r = cv.read(report.draw(standard(EN, 3)), "other")
    assert r.status == "復号内容が不一致"

@pytest.mark.parametrize("scale", [2, 4, 8, 12])
@pytest.mark.parametrize("border", [4, 8])
def test_zxing_render_conditions(scale, border):
    assert decoders.ZXingDecoder().read(report.draw(standard(JA, 10, "M"), scale, border), JA).match

def test_summary_by_version():
    rows = [dict(v=3, results=[dict(name="OpenCV", available=True, match=m)]) for m in (True, False)]
    assert report.summarize(rows, "v") == {"3": {"total": 2, "OpenCV": 1}}

def test_statistics_separate_detection_and_decode():
    base = dict(available=True, detected=True, decoded=False, match=False, error="", ms=2.0)
    rows = [dict(results=[base | dict(name="OpenCV"), dict(name="ZBar", available=False)]),
            dict(results=[base | dict(name="OpenCV", detected=False, error="x", ms=4.0)])]
    s = report.statistics(rows)
    assert (s["OpenCV"]["detected"], s["OpenCV"]["decoded"], s["OpenCV"]["exceptions"]) == (1, 0, 1)
    assert s["OpenCV"]["detected_rate"] == .5 and s["OpenCV"]["ms_mean"] == 3 and s["OpenCV"]["ms_max"] == 4
    assert s["ZBar"]["unavailable"] == 1 and s["ZBar"]["match_rate"] is None

def test_csv(tmp_path):
    img = report.draw(standard(JA, 10))
    rows = [dict(mode="standard", v=10, ecl="L", tag="ja", results=[
        r.__dict__ | {"status": r.status} for r in decoders.diagnose(img, JA)])]
    report.write_csv(tmp_path / "r.csv", rows)
    text = (tmp_path / "r.csv").read_text(encoding="utf-8-sig")
    assert text.splitlines()[0] == ",".join(report.CSV_FIELDS) and len(text.splitlines()) == 4

def test_without_pyzbar(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "pyzbar", None)  # 未導入を再現
    r = decoders.ZBarDecoder().read(report.draw(standard(EN, 3)), EN)
    assert not r.available and not r.match and r.status in ("未導入", "利用不可")
    s = engine.Settings(text=JA, mode="standard", version=10, auto=False)
    assert engine.generate(s)["checks"]["ZXing"]  # 通常の生成は影響を受けない

@pytest.mark.parametrize("error", [ImportError("Unable to find zbar shared library"), FileNotFoundError("libzbar-64.dll")])
def test_zbar_library_missing(monkeypatch, error):
    import builtins
    real = builtins.__import__
    def fake(name, *args, **kwargs):
        if name == "pyzbar": raise error
        return real(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", fake)
    r = decoders.ZBarDecoder().read(None, "a")
    assert not r.available and r.status == "利用不可" and type(error).__name__ in r.error

@pytest.mark.parametrize("text", ["こんにちは世界", "ﾊﾝｶｸｶﾅ①②㈱髙﨑", "波～〜ダッシュ―‐−", "絵文字👨‍👩‍👧🎨", "https://example.com/日本?q=テスト", "長文です。" * 40])
def test_zbar_and_zxing_utf8(text):
    try: from pyzbar import pyzbar  # noqa: F401
    except (ImportError, OSError) as e: pytest.skip(f"ZBarを利用できません: {e}")  # Windowsでは DLL欠如がOSError
    img = engine.render(core.standard(text, core.min_version(text, core.ECL["M"]), core.ECL["M"]), engine.Settings())
    assert decoders.ZXingDecoder().read(img, text).match
    r = decoders.ZBarDecoder().read(img, text)
    assert r.match, r.text

def test_phone_samples(tmp_path):
    import make_phone_samples as phone
    rows = phone.make(tmp_path)
    assert len(rows) == 6 and {r["phone"] for r in rows} == {"未確認"}
    assert {(r["version"], r["ecl"], r["pixels"]) for r in rows} == {(10, "M", 520)}
    assert all(r["ZXing"] == "成功" for r in rows)
