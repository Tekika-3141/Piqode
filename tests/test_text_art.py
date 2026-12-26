import os, subprocess, sys
from pathlib import Path
import numpy as np, pytest
import cli
from qr_art import core, engine, preview

HERE = Path(__file__).resolve().parent

@pytest.mark.parametrize("text", ["猫", "TEKIKA\n★3141★", "こんにちは\n世界！"])
def test_text_is_drawn(text):
    # 他のテストが指定するoffscreenは、Windows/macOSでOSのフォントを読めないので別プロセスで描く
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    env["PYTHONPATH"] = os.pathsep.join(str(p) for p in (HERE.parent, HERE))
    code = "import sys, test_text_art; test_text_art.check_drawn(sys.argv[1])"
    p = subprocess.run([sys.executable, "-c", code, text], env=env, capture_output=True)
    assert p.returncode == 0, p.stderr.decode(errors="replace")

def check_drawn(text):
    s = engine.Settings(art_text=text, auto=True, max_version=20)
    r = engine.generate(s)
    m = core.matrix(r["qr"])
    dark = engine.target(s, len(m))[0]
    area = np.zeros(m.shape, bool)
    for x, y in core.positions(r["qr"]): area[y, x] = True
    ink = dark & area
    assert (m == dark)[ink].mean() > .95 and all(r["checks"].values())
    assert r["text"] == "https://example.com"  # 絵の文字は格納しない

def test_text_over_image_and_preview(tmp_path):
    from PIL import Image
    Image.new("RGB", (100, 100), "black").save(tmp_path/"a.png")
    s = engine.Settings(image=str(tmp_path/"a.png"), art_text="A")
    a = np.array(engine.target_gray(s, 57))
    assert (a == 255).any() and (a == 0).any()  # 白い縁と文字
    assert preview.compute(engine.Settings(art_text="A"), 10).dark.any()

def test_blank_text_needs_image():
    with pytest.raises(ValueError): engine.generate(engine.Settings(art_text="  "))

def test_cli(tmp_path):
    assert cli.main(["x", "--art-text", "OK", "-q", "-o", str(tmp_path/"a.png")]) == 0
