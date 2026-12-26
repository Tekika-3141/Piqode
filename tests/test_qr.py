import numpy as np, pytest, segno
from PIL import Image, ImageDraw
from qr_art import core, engine

@pytest.fixture(scope="module")
def pic(tmp_path_factory):
    p = tmp_path_factory.mktemp("i") / "a.png"
    im = Image.new("L", (200, 200), 255); ImageDraw.Draw(im).ellipse((30, 30, 170, 170), outline=0, width=20); im.save(p)
    return str(p)

def gmul(a, b):
    r = 0
    while b:
        if b & 1: r ^= a
        a = (a << 1) ^ (0x11D if a & 0x80 else 0); b >>= 1
    return r

@pytest.mark.parametrize("ver,ecl,mask", [(v, "LMQH"[v % 4], v % 8) for v in range(1, 41)])
def test_art_rs_syndromes(pic, ver, ecl, mask):
    e = core.ECL[ecl]
    dark, w = engine.target(engine.Settings(image=pic), 17 + 4*ver)
    qr = core.build(core.header("A1", ver, e), ver, e, mask, dark, w)
    lens, necc, order = core.layout(ver, e)
    pos = core.positions(qr); blocks = [dict() for _ in lens]
    for n, (b, i) in enumerate(order):
        v = 0
        for x, y in pos[n*8:n*8+8]: v = v*2 | (qr.get_module(x, y) ^ (core.MASKS[mask](x, y) == 0))
        blocks[b][i] = v
    for block in blocks:
        root = 1
        for _ in range(necc):
            acc = 0
            for i in range(len(block)): acc = gmul(acc, root) ^ block[i]
            assert acc == 0
            root = gmul(root, 2)

@pytest.mark.parametrize("ver", range(1, 41))
def test_standard_matches_segno(ver):
    # 終端後が境界に揃わない数字列なら segno の余分な0x00が出ないので、補正なしで比較できる
    for ecl in "LMQH":
        for mask in range(8) if ver in (1, 7, 27) else [ver % 8]:
            a = core.matrix(core.standard("1234567", ver, core.ECL[ecl], mask))
            b = segno.make("1234567", version=ver, error=ecl, mask=mask, mode="numeric", boost_error=False).matrix
            assert np.array_equal(a, np.array(b, bool))

@pytest.mark.parametrize("text", ["0123456789"*5, "HELLO WORLD $%*+-./:", "https://example.com/?a=1&b=%20", "日本語テスト🎨", "長文です。"*12])
def test_roundtrip(pic, text):
    for mode in ("standard", "art"):
        assert engine.generate(engine.Settings(text=text, image=pic, mode=mode, mask=2, auto=False))["checks"]["ZXing"]

def test_capacity():
    with pytest.raises(ValueError): core.header("x"*100, 1, core.ECL["H"])

def test_project_and_svg(tmp_path):
    s = engine.Settings(text="日本", mode="standard")
    engine.save_project(s, tmp_path/"p.json")
    assert engine.load_project(tmp_path/"p.json") == s
    assert "<path" in engine.svg(core.standard("a", 1, core.ECL["L"]), s)

@pytest.mark.parametrize("text", ["abc0123456789012345XYZ", "注文番号123456789012 ABC-DEF です🎨", "a1"*30])
def test_mixed(text):
    s = engine.Settings(text=text, mode="standard")
    assert all(engine.generate(s)["checks"].values()) or engine.generate(s)["checks"]["ZXing"]
    one = core.QrSegment.make_bytes(text.encode())
    assert core.used_bits(text, 10) <= (20 if text.isascii() else 32) + len(one.get_data())

def test_auto_manual_cancel_progress(pic):
    seen = []
    s = engine.Settings(image=pic, auto=True, max_version=12, candidates=2, mask=1)
    r = engine.generate(s, lambda d, t, m: seen.append((d, t)))
    assert r["qr"].get_version() in (5, 12) and seen[0] == (0, 4) and seen[-1] == (4, 4) and r["min_version"] == 2
    with pytest.raises(engine.Cancelled): engine.generate(s, cancelled=lambda: True)
    with pytest.raises(ValueError): engine.generate(engine.Settings(text="x"*100, image=pic, auto=False, version=1))

@pytest.mark.parametrize("bad", [dict(fg='"/><script>'), dict(version=41), dict(mask=9), dict(scale="8"), dict(ecl="Z")])
def test_bad_project(tmp_path, bad):
    import json
    (tmp_path/"p.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError): engine.load_project(tmp_path/"p.json")

def test_svg_matches_matrix():
    import re, xml.etree.ElementTree as ET
    qr = core.standard("svg", 3, core.ECL["M"])
    path = ET.fromstring(engine.svg(qr, engine.Settings()))[1].get("d")
    m = np.zeros_like(core.matrix(qr))
    for x, y in re.findall(r"M(\d+),(\d+)", path): m[int(y)-4, int(x)-4] = True
    assert np.array_equal(m, core.matrix(qr))

@pytest.mark.parametrize("ver", [1, 10, 27])
def test_mixed_bruteforce(ver):
    import itertools, random
    def brute(t):
        best = 10**9
        for modes in itertools.product(range(3), repeat=len(t)):
            total, i = 0, 0
            for m, g in itertools.groupby(modes):
                part = t[i:i+len(list(g))]; i += len(part)
                if (m == 0 and not set(part) <= set("0123456789")) or (m == 1 and not set(part) <= core.ALNUM): break
                n = len(part.encode()) if m == 2 else len(part)
                total += 4 + core.MODES[m].num_char_count_bits(ver) + [n//3*10 + [0, 4, 7][n % 3], n//2*11 + n % 2*6, n*8][m]
            else: best = min(best, total)
        return best + (0 if t.isascii() else 12)
    rnd = random.Random(ver)
    for _ in range(150):
        t = "".join(rnd.choice("012345A $.a日é🎨") for _ in range(rnd.randint(1, 8)))
        assert core.used_bits(t, ver) == brute(t), t

@pytest.fixture(scope="module")
def decoded(pic):
    cache = {}
    def get(mode, ver, ecl, text="QR 123 テスト"):
        if (mode, ver, ecl, text) not in cache:
            e = core.ECL[ecl]
            s = engine.Settings(text=text, image=pic)
            qr = core.standard(s.text, ver, e) if mode == "standard" else core.build(core.header(s.text, ver, e), ver, e, 2, *engine.target(s, 17 + 4*ver))
            cache[mode, ver, ecl, text] = engine.validate(engine.render(qr, s), s.text)
        return cache[mode, ver, ecl, text]
    return get

@pytest.mark.parametrize("decoder", ["ZXing", "OpenCV"])
@pytest.mark.parametrize("ecl", list("LMQH"))
@pytest.mark.parametrize("ver", [3, 10, 20, 30, 40])
@pytest.mark.parametrize("mode", ["standard", "art"])
def test_decode_matrix(decoded, mode, ver, ecl, decoder):
    assert decoded(mode, ver, ecl)[decoder]

def test_cancel_inside_candidate(pic):
    calls = []
    with pytest.raises(engine.Cancelled):
        engine.generate(engine.Settings(image=pic, auto=False), cancelled=lambda: calls.append(1) or len(calls) > 2)

def test_png(tmp_path):
    img = engine.render(core.standard("png", 2, core.ECL["M"]), engine.Settings())
    img.save(tmp_path/"a.png")
    assert engine.validate(Image.open(tmp_path/"a.png"), "png")["ZXing"]

def test_gui(pic, monkeypatch):
    import os, time
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    import gui
    app = QApplication.instance() or QApplication([])
    w = gui.Window(); w.w["image"].setText(pic); w.w["auto"].setChecked(False)
    def run(cancel):
        w.generate(); assert not w.w["text"].isEnabled()
        if cancel: w.cancel()
        while w.worker.isRunning(): app.processEvents(); time.sleep(.02)
        app.processEvents(); assert w.w["text"].isEnabled()
    run(True); assert w.result is None
    run(False); assert w.result is not None

@pytest.mark.parametrize("decoder", ["ZXing", "OpenCV"])
@pytest.mark.parametrize("ecl", list("LMQH"))
@pytest.mark.parametrize("ver", [3, 10, 20, 30, 40])
@pytest.mark.parametrize("mode", ["standard", "art"])
def test_decode_matrix_ascii(decoded, mode, ver, ecl, decoder):
    assert decoded(mode, ver, ecl, "QR 123 test")[decoder]
