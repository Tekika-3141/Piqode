import numpy as np, pytest, zxingcpp
from PIL import Image
import cli
from qr_art import core, engine

@pytest.mark.parametrize("text", ["漢字テスト", "番号ABC123は東京", "点茗"])
def test_kanji(text):
    r = engine.generate(engine.Settings(text=text, mode="standard", kanji=True))
    assert isinstance(r["text"], core.Kanji)
    assert zxingcpp.read_barcode(r["image"]).text == text
    assert core.used_bits(r["text"], 5) < core.used_bits(text, 5)

def test_kanji_falls_back():
    assert not isinstance(core.prepare("漢字🎨", True), core.Kanji)
    assert not isinstance(core.prepare("abc", True), core.Kanji)

def test_region_antialias_svg(tmp_path):
    (tmp_path/"a.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect width="50" height="100" fill="black"/></svg>')
    s = engine.Settings(image=str(tmp_path/"a.svg"), region="0,0,0.5,1", crop=False, antialias=True)
    a = np.array(engine.target_gray(s, 21))
    assert a.shape == (21, 21) and a[10, 10] == np.array(engine.target_gray(s, 21))[10, 10]
    full = np.array(engine.target_gray(engine.Settings(image=str(tmp_path/"a.svg")), 20))
    assert full[10, 2] < 50 and full[10, 17] > 200

def test_bad_region():
    with pytest.raises(ValueError): engine.parse_region("0,0,2,1")

def test_ssim():
    a = np.random.default_rng(0).integers(0, 256, (30, 30))
    assert engine.ssim(a, a) == pytest.approx(1) and engine.ssim(a, 255 - a) < 0

def test_cli_new_options(tmp_path):
    Image.new("RGB", (64, 64), "gray").save(tmp_path/"a.png")
    assert cli.main(["漢字", "--kanji", "--antialias", "--region", "0,0,1,0.5", "-i", str(tmp_path/"a.png"), "-q", "-o", str(tmp_path/"q.png")]) == 0
