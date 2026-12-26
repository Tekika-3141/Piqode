import json
from qr_art import engine

def test_project_format(tmp_path):
    p = tmp_path / "p.json"
    engine.save_project(engine.Settings(version=12), p)
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["format"] == "piqode-project" and data["format_version"] == 1 and data["version"] == 12
    data["web_only"] = 1
    p.write_text(json.dumps(data), encoding="utf-8")
    assert engine.load_project(p).version == 12

def test_text_without_background():
    s = engine.Settings(image="nothing.png", art_text="A", art_background=False)
    assert engine.target_gray(s, 57).getpixel((0, 0)) == 255
