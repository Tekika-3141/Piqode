import os
import numpy as np, pytest
from PIL import Image
import cli
from qr_art import engine

def test_16bit_and_mpo(tmp_path):
    Image.fromarray(np.tile(np.linspace(0, 65535, 64), (64, 1)).astype(np.uint16)).save(tmp_path/"a.png")
    assert 100 < np.array(engine.load_rgb(tmp_path/"a.png")).mean() < 155
    im = Image.new("RGB", (64, 64), "white")
    im.save(tmp_path/"m.jpg", format="MPO", save_all=True, append_images=[im])
    assert engine.load_rgb(tmp_path/"m.jpg").size == (64, 64)

@pytest.mark.parametrize("ext", ["gif", "tif", "ico", "tga", "ppm"])
def test_formats(tmp_path, ext):
    Image.new("RGB", (64, 64), "red").save(tmp_path/f"a.{ext}")
    assert engine.load_rgb(tmp_path/f"a.{ext}").getpixel((5, 5))[0] > 200

def test_cache_follows_file(tmp_path):
    for color, value in (("white", 255), ("black", 0)):
        Image.new("RGB", (32 + value % 7, 32), color).save(tmp_path/"a.png")
        assert engine.load_rgb(tmp_path/"a.png").getpixel((0, 0))[0] == value

def test_warnings():
    assert not engine.color_warnings(engine.Settings())
    assert engine.color_warnings(engine.Settings(fg="#ffff00"))
    assert len(engine.color_warnings(engine.Settings(fg="#ffffff", bg="#000000"))) == 1

@pytest.mark.parametrize("name", ["a", "a.svg", "a.pdf", "a.jpg", "a.webp", "a.tif"])
def test_cli(tmp_path, name):
    assert cli.main(["hello", "--mode", "standard", "--print-mm", "30", "-q", "-o", str(tmp_path/name)]) == 0
    assert os.path.getsize(tmp_path/(name if "." in name else name + ".png")) > 0

def test_cli_error(tmp_path):
    assert cli.main(["x", "-i", "none.png", "-o", str(tmp_path/"a.png")]) == 1

def test_cli_without_arguments_shows_help(capsys):
    assert cli.main([]) == 2
    out = capsys.readouterr().out
    assert "piqode-cli" in out and "--art-text" in out
