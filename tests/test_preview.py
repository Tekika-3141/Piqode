"""生成前プレビュー。本番と同じ目標が表示されることと、GUIの更新順序を確認する。"""
import os, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np, pytest
from PIL import Image, ImageDraw
from PySide6.QtWidgets import QApplication
from qr_art import core, engine, preview
import preview_widget

app = QApplication.instance() or QApplication([])

@pytest.fixture
def picture(tmp_path):
    im = Image.new("RGB", (320, 200), (235, 235, 235)); d = ImageDraw.Draw(im)
    d.ellipse((90, 30, 230, 170), fill=(20, 20, 20)); d.line((0, 0, 319, 199), fill=(60, 60, 60), width=3)
    p = tmp_path / "画像.png"; im.save(p)
    preview._cache.clear()
    return str(p)

def wait(panel, seconds=30):
    end = time.monotonic() + seconds
    while panel.busy():
        assert time.monotonic() < end; app.processEvents(); time.sleep(.005)
    app.processEvents()

@pytest.mark.parametrize("v", range(1, 41))
def test_module_count(picture, v):
    n = 21 + 4 * (v - 1)
    assert preview.module_count(v) == n == core.standard("1", v, core.ECL["L"]).get_size()
    p = preview.compute(engine.Settings(image=picture), v)
    assert p.dark.shape == (n, n) and p.dark.dtype == bool and p.version == v

@pytest.mark.parametrize("bad", [0, 41])
def test_module_count_range(bad):
    with pytest.raises(ValueError): preview.module_count(bad)

def test_binarize(tmp_path):
    im = Image.new("L", (100, 100), 255); ImageDraw.Draw(im).rectangle((0, 0, 49, 99), fill=0)
    im.save(tmp_path / "half.png")
    dark = preview.compute(engine.Settings(image=str(tmp_path / "half.png")), 1).dark
    assert dark[:, :10].all() and not dark[:, 11:].any()
    inverted = preview.compute(engine.Settings(image=str(tmp_path / "half.png"), invert=True), 1).dark
    assert inverted[:, 11:].all() and not inverted[:, :10].any()

def test_aspect_and_position(tmp_path):
    im = Image.new("L", (200, 100), 255); ImageDraw.Draw(im).rectangle((0, 0, 49, 99), fill=0)
    im.save(tmp_path / "wide.png"); path = str(tmp_path / "wide.png")
    left = preview.compute(engine.Settings(image=path, image_x=1.0), 1).dark    # 左側を切り抜く
    right = preview.compute(engine.Settings(image=path, image_x=-1.0), 1).dark   # 右側を切り抜く
    assert left[:, :9].all() and not left[:, 12:].any() and not right.any()
    padded = preview.compute(engine.Settings(image=path, crop=False), 1).dark  # 全体を収める: 上下は白
    assert not padded[:4].any() and not padded[-4:].any() and padded[10, :4].all() and not padded[10, 7:].any()

@pytest.mark.parametrize("options", [dict(), dict(crop=False, invert=True), dict(zoom=2.0, image_x=.6, image_y=.6, keep_thin=True),
                                     dict(brightness=1.4, contrast=1.5, threshold=90)])
@pytest.mark.parametrize("mode", ["art", "extreme"])
def test_preview_equals_production_target(picture, monkeypatch, mode, options):
    """本番の core.build に渡された目標と、プレビューの配列が一致する"""
    seen, build = {}, core.build
    def spy(data, ver, ecl, mask, dark, weight, *rest):
        seen.setdefault(ver, []).append(np.array(dark, copy=True))
        return build(data, ver, ecl, mask, dark, weight, *rest)
    monkeypatch.setattr(core, "build", spy)
    s = engine.Settings(image=picture, mode=mode, auto=False, version=8, mask=2, **options)
    engine.generate(s)
    shown = preview.compute(s, 8).dark
    assert seen[8] and all(np.array_equal(d, shown) for d in seen[8])
    assert len(seen[8]) == (2 if mode == "extreme" else 1)  # extremeは輪郭の重みが2通り、白黒は同一

def test_preview_uses_shared_function_without_optimisation(picture, monkeypatch):
    calls, target = [], engine.target
    monkeypatch.setattr(engine, "target", lambda s, n: calls.append(n) or target(s, n))
    def forbidden(*a, **k): raise AssertionError("プレビューでQR生成が呼ばれた")
    for owner, name in ((core, "build"), (core, "standard"), (engine, "generate"), (engine, "validate")):
        monkeypatch.setattr(owner, name, forbidden)
    panel = preview_widget.PreviewPanel()
    panel.request(engine.Settings(image=picture, auto=False, version=7)); wait(panel)
    assert calls == [45] and len(panel.grid.dark) == 45

def test_cache_follows_file_and_settings(picture):
    s = engine.Settings(image=picture)
    first = preview.compute(s, 5)
    assert preview.compute(s, 5) is first and preview.compute(s, 6) is not first
    Image.new("L", (50, 50), 0).save(picture); os.utime(picture, ns=(1, 1))
    assert not np.array_equal(preview.compute(s, 5).dark, first.dark)

def test_auto_version_is_provisional(picture):
    v, note = preview.preview_version(engine.Settings(image=picture, auto=True, max_version=12))
    assert v == 12 and "暫定" in note
    assert preview.preview_version(engine.Settings(auto=False, version=9)) == (9, "手動指定")
    v, note = preview.preview_version(engine.Settings(text="x" * 5000, auto=True))
    assert "決められません" in note

def test_no_image_and_bad_images(tmp_path):
    panel = preview_widget.PreviewPanel()
    panel.request(engine.Settings()); wait(panel)
    assert panel.grid.dark is None and panel.title.text() == preview_widget.GUIDE
    (tmp_path / "broken.png").write_bytes(b"\x89PNG\r\n\x1a\nbroken")
    Image.new("L", (8, 8)).save(tmp_path / "a.eps")
    for name in ("broken.png", "a.eps", "none.png"):
        panel.request(engine.Settings(image=str(tmp_path / name))); wait(panel)
        assert panel.grid.dark is None and "プレビューできません" in panel.title.text(), name

def test_latest_setting_wins(picture, monkeypatch):
    compute, calls = preview.compute, []
    def slow(s, v):
        calls.append(v); time.sleep(.25); return compute(s, v)
    monkeypatch.setattr(preview, "compute", slow)
    panel = preview_widget.PreviewPanel()
    panel.request(engine.Settings(image=picture, auto=False, version=3))
    end = time.monotonic() + 10
    while not calls: assert time.monotonic() < end; app.processEvents(); time.sleep(.005)
    for v in (4, 5, 6, 20):  # 計算中に続けて変更
        panel.request(engine.Settings(image=picture, auto=False, version=v))
        assert panel.grid.dark is None  # 古い版は残さない
    wait(panel)
    assert len(panel.grid.dark) == 97 and "Version 20 " in panel.title.text() and calls == [3, 20]

def test_window_flow(picture):
    import gui
    w = gui.Window(); w.show()
    w.apply(engine.Settings(image=picture, auto=False, version=3)); wait(w.preview)
    assert len(w.preview.grid.dark) == 29 and w.tabs.currentWidget() is w.preview
    w.w["version"].setValue(10); wait(w.preview)
    assert len(w.preview.grid.dark) == 57 and "57×57" in w.preview.title.text()
    w.w["auto"].setChecked(True); w.w["max_version"].setValue(9); wait(w.preview)
    assert "暫定" in w.preview.title.text()
    w.generate()
    end = time.monotonic() + 120
    while w.worker.isRunning(): assert time.monotonic() < end; app.processEvents(); time.sleep(.01)
    app.processEvents(); wait(w.preview)
    final = w.result[0]["qr"].get_version()
    assert w.tabs.currentIndex() == 0 and len(w.preview.grid.dark) == 21 + 4 * (final - 1)
    assert "生成で確定" in w.preview.title.text()
    w.w["threshold"].setValue(100); wait(w.preview)
    assert "生成で確定" not in w.preview.title.text()
    w.w["image"].setText(""); wait(w.preview)
    assert w.preview.grid.dark is None
    w.close()

@pytest.mark.parametrize("v", [1, 10, 40])
def test_cells_are_sharp(picture, v):
    grid = preview_widget.ModuleGrid(); grid.resize(400, 400)
    dark = preview.compute(engine.Settings(image=picture), v).dark
    grid.set_dark(dark); grid.resize(400, 400)
    img = grid.grab().toImage()
    dpr = img.devicePixelRatio(); cell, x, y = grid.geometry_px()
    assert dpr == grid.devicePixelRatioF() and cell >= 1
    n = len(dark)
    for i in range(0, n, max(1, n // 12)):
        for j in range(0, n, max(1, n // 12)):
            inner = [img.pixelColor(x + j * cell + dx, y + i * cell + dy).red()
                     for dx in range(1 if cell >= 6 else 0, cell) for dy in range(1 if cell >= 6 else 0, cell)]
            assert set(inner) == {0 if dark[i, j] else 255}, (i, j)
