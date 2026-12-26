"""GUIを実際に操作する自動確認。 python tools/windows_check.py [-o windows_check_report.json]
見た目、IMEでの手入力、ファイル選択ダイアログ、実機読取は確認できない。"""
import argparse, json, os, platform, sys, tempfile, time, traceback
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("-o", "--output", default="windows_check_report.json")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(errors="replace")
    results = []

    def check(name, fn):
        start = time.monotonic()
        try: fn(); ok, note = True, ""
        except Exception as e:
            ok, note = False, f"{type(e).__name__}: {e}"; traceback.print_exc()
        results.append(dict(name=name, ok=ok, note=note, seconds=round(time.monotonic() - start, 2)))
        print(("OK  " if ok else "NG  ") + name, note)

    def imports():
        import cv2, zxingcpp, PySide6, numpy, PIL, qrcodegen
    check("依存ライブラリのインポート", imports)
    from PIL import Image, ImageDraw
    from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
    import gui
    from qr_art import engine
    app = QApplication.instance() or QApplication([])
    warnings = []
    QMessageBox.warning = staticmethod(lambda *a: warnings.append(a[-1]))  # ダイアログで停止しないようにする

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "日本語 フォルダ"; folder.mkdir()
        pic = folder / "画像.png"
        im = Image.new("RGB", (300, 200), "white"); ImageDraw.Draw(im).ellipse((60, 20, 240, 180), fill="black"); im.save(pic)
        w = gui.Window()

        def show():
            w.show(); app.processEvents(); assert w.isVisible()
        check("GUIの表示", show)

        def wait():
            end = time.monotonic() + 600
            while w.worker.isRunning():
                assert time.monotonic() < end, "タイムアウト"
                app.processEvents(); time.sleep(.02)
            app.processEvents()

        def dialog(attr, path):
            setattr(QFileDialog, attr, staticmethod(lambda *a, **k: (str(path), "")))

        def load_image():
            dialog("getOpenFileName", pic); w.open_image()
            assert w.w["image"].text() == str(pic); engine.open_image(str(pic))
        check("画像の読み込み(日本語パス)", load_image)

        def preview_wait():
            end = time.monotonic() + 60
            while w.preview.busy():
                assert time.monotonic() < end, "プレビューがタイムアウト"
                app.processEvents(); time.sleep(.01)
            app.processEvents()

        def preview_update():
            for v, n in ((1, 21), (10, 57), (40, 177)):
                w.apply(engine.Settings(image=str(pic), auto=False, version=v)); preview_wait()
                assert len(w.preview.grid.dark) == n, (v, w.preview.title.text())
                assert not w.preview.grid.grab().isNull()
        check("目標プレビューの表示と更新", preview_update)

        def generate(mode, text):
            def run():
                w.apply(engine.Settings(text=text, image=str(pic), mode=mode, auto=True, max_version=12, candidates=2))
                warnings.clear(); w.generate(); wait()
                assert w.result is not None, warnings
                assert w.result[0]["checks"]["ZXing"], w.result[0]["checks"]
                w.redraw(); assert not w.view.pixmap().isNull()
            return run
        for mode, label in (("standard", "Standard"), ("art", "Art"), ("extreme", "Extreme Art")):
            for kind, text in (("日本語", "日本語の入力テスト🎨"), ("URL", "https://example.com/?q=テスト")):
                check(f"{label}生成({kind})", generate(mode, text))

        def save(ext):
            def run():
                out = folder / f"出力.{ext}"; dialog("getSaveFileName", out)
                warnings.clear(); w.export(); assert out.stat().st_size > 0, warnings
                if ext == "png": engine.open_image(str(out))
                else:
                    import xml.etree.ElementTree as ET; ET.parse(out)
            return run
        check("PNG保存", save("png")); check("SVG保存", save("svg"))

        def project():
            out = folder / "設定.json"; before = w.settings()
            dialog("getSaveFileName", out); w.save()
            w.apply(engine.Settings()); dialog("getOpenFileName", out); w.load()
            assert w.settings() == before
        check("JSON保存・読込", project)

        def cancel():
            w.apply(engine.Settings(image=str(pic), mode="extreme", auto=True, max_version=20))
            w.generate(); w.cancel(); wait()
            assert w.result is None and "キャンセル" in w.info.text() and w.run_button.isEnabled()
        check("生成中のキャンセル", cancel)
        check("キャンセル後の再実行", generate("art", "rerun"))
        check("連続した再実行", generate("art", "rerun 2"))

        def without_zbar():
            saved = sys.modules.get("pyzbar", False)
            sys.modules["pyzbar"] = None  # 未導入を模擬
            try:
                generate("art", "without zbar")()
                zbar = next(d for d in w.result[0]["diagnosis"] if d.name == "ZBar")
                assert not zbar.available and zbar.status == "未導入", zbar
            finally:
                if saved is False: del sys.modules["pyzbar"]
                else: sys.modules["pyzbar"] = saved
        check("ZBar未導入(模擬)でも生成できる", without_zbar)
        w.close()

    env = dict(os=platform.platform(), system=platform.system(), python=platform.python_version(),
               qt_platform=app.platformName(), device_pixel_ratio=app.primaryScreen().devicePixelRatio())
    # 模擬ではない実際のZBarの状態(DLLが読めるか)を記録する。合否には含めない
    from qr_art import core, decoders
    z = decoders.ZBarDecoder().read(engine.render(core.standard("zbar", 2, core.ECL["M"]), engine.Settings()), "zbar")
    env["zbar"] = z.status + (f" ({z.error})" if z.error else "")
    failed = sum(not r["ok"] for r in results)
    Path(args.output).write_text(json.dumps(dict(environment=env, results=results), ensure_ascii=False, indent=1), encoding="utf-8")
    print(env, f"\n{len(results) - failed}/{len(results)} OK ->", args.output)
    raise SystemExit(1 if failed else 0)

if __name__ == "__main__": main()
