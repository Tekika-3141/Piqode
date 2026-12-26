"""スマートフォン実機確認用のQRを同じ出力条件で作る。
python tools/make_phone_samples.py [-o phone_samples] [--image 画像]"""
import argparse, csv, json, os, sys
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageDraw
from qr_art import engine, decoders

JA, URL, ALNUM = "QR読取テスト 日本語🎨", "https://example.com/qr?id=123&lang=ja", "QR ART TEST 12345"
SAMPLES = [("01_standard_ja", "standard", JA), ("02_standard_url", "standard", URL),
           ("03_art_ja", "art", JA), ("04_art_alnum", "art", ALNUM),
           ("05_extreme_ja", "extreme", JA), ("06_extreme_alnum", "extreme", ALNUM)]
COMMON = dict(version=10, ecl="M", auto=False, scale=8, border=4)  # 全サンプル共通の出力条件

def make(out, image=None):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    if image is None:
        image = out / "source.png"
        im = Image.new("L", (400, 400), 255); d = ImageDraw.Draw(im)
        d.ellipse((50, 50, 350, 350), outline=0, width=40); d.ellipse((160, 160, 240, 240), fill=0); im.save(image)
    rows = []
    for name, mode, text in SAMPLES:
        s = engine.Settings(text=text, image=str(image), mode=mode, **COMMON)
        r = engine.generate(s); r["image"].save(out / f"{name}.png")
        row = dict(file=f"{name}.png", mode=mode, text=text, version=r["qr"].get_version(), ecl=s.ecl,
                   mask=r["qr"].get_mask(), pixels=r["image"].width)
        row.update({d.name: d.status for d in decoders.diagnose(r["image"], text)})
        rows.append(row | {"phone": "未確認"})
    (out / "manifest.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out / "manifest.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
    table = "".join(f"| {r['file']} | {r['text']} |  |  |  |\n" for r in rows)
    (out / "CHECKLIST.md").write_text(
        "# 実機読取チェック(未実施)\n"
        "## 手順\n1. PNGをPCの画面に100%以上で表示する(縮小表示しない。画面の明るさは高め)。\n"
        "2. スマートフォン標準のカメラで正面から読む。10秒で読めなければ「いいえ」。\n"
        "3. 開かずに内容を表示またはコピーして、期待する内容と一字一句比べる(URLは開く前に確認)。\n"
        "4. 別の読取アプリでも試した場合は行を分けて記録する。\n\n"
        "## 結果(実際に確認したものだけ記入)\n"
        "端末名 / OS / 読取アプリ: \n\n| ファイル | 期待する内容 | 読めた(はい/いいえ) | 内容一致 | 備考 |\n|---|---|---|---|---|\n" + table,
        encoding="utf-8")
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", default="phone_samples"); ap.add_argument("--image")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(errors="replace")
    for r in make(a.output, a.image):
        print(r["file"], f"v{r['version']}{r['ecl']} mask{r['mask']}", {k: r[k] for k in ("ZXing", "OpenCV", "ZBar")})

if __name__ == "__main__": main()
