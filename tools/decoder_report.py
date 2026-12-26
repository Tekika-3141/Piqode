"""OpenCV復号の切り分けレポート。 python tools/decoder_report.py [-o report.json] [--csv report.csv]"""
import argparse, csv, json, os, platform, sys, tempfile
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dataclasses import asdict
from importlib.metadata import version
import numpy as np, cv2
from PIL import Image, ImageDraw
from qr_art import core, engine, decoders

VERSIONS, ECLS = (3, 10, 20, 30, 40), "LMQH"
TEXTS = {"ja": "QR 123 テスト", "ascii": "QR 123 test"}

def cases(picture):
    """tests/test_qr.py の復号行列と同じ80条件"""
    for mode in ("standard", "art"):
        for v in VERSIONS:
            for ecl in ECLS:
                for tag, text in TEXTS.items():
                    e, s = core.ECL[ecl], engine.Settings(text=text, image=picture)
                    qr = core.standard(text, v, e) if mode == "standard" else core.build(
                        core.header(text, v, e), v, e, 2, *engine.target(s, 17 + 4*v))
                    yield dict(mode=mode, v=v, ecl=ecl, tag=tag, text=text), qr

def picture(path):
    im = Image.new("L", (200, 200), 255)
    ImageDraw.Draw(im).ellipse((30, 30, 170, 170), outline=0, width=20); im.save(path)
    return str(path)

def draw(qr, scale=8, border=4):
    a = np.pad(core.matrix(qr), border)
    return Image.fromarray(np.where(a, 0, 255).astype(np.uint8).repeat(scale, 0).repeat(scale, 1))

CONDITIONS = {**{f"scale{n}": dict(scale=n) for n in (2, 3, 4, 5, 6, 7, 8, 10, 12, 16)},
              **{f"border{n}": dict(border=n) for n in (4, 6, 8, 16)}}  # border 4未満は規格外なので除く

def only_finders(qr):
    """位置検出パターンだけ残した画像(検出失敗がデータ部の模様に由来するかを見る)"""
    q = core.matrix(qr); n = len(q); k = np.zeros_like(q)
    for y, x in ((0, 0), (0, n-7), (n-7, 0)): k[y:y+7, x:x+7] = q[y:y+7, x:x+7]
    return Image.fromarray(np.where(np.pad(k, 4), 0, 255).astype(np.uint8).repeat(8, 0).repeat(8, 1))

def summarize(rows, key):
    out = {}
    for r in rows:
        g = out.setdefault(str(r[key]), {"total": 0})
        g["total"] += 1
        for d in r["results"]:
            if d["available"]: g[d["name"]] = g.get(d["name"], 0) + d["match"]
    return out

def statistics(rows):
    """デコーダー別の件数・率・内部例外数・処理時間。ZXingは検出と復号を分離できない。"""
    out = {}
    for r in rows:
        for d in r["results"]:
            g = out.setdefault(d["name"], dict(total=0, detected=0, decoded=0, match=0, exceptions=0, unavailable=0, ms=[]))
            if not d["available"]: g["unavailable"] += 1; continue
            g["total"] += 1
            for k in ("detected", "decoded", "match"): g[k] += bool(d[k])
            g["exceptions"] += bool(d["error"]); g["ms"].append(d["ms"])
    for g in out.values():
        ms, n = g.pop("ms"), g["total"]
        for k in ("detected", "decoded", "match"): g[k + "_rate"] = g[k] / n if n else None
        g["ms_mean"] = sum(ms) / len(ms) if ms else None
        g["ms_max"] = max(ms, default=None)
    return out

CSV_FIELDS = ["mode", "v", "ecl", "tag", "decoder", "available", "status", "detected", "decoded", "match", "error", "ms"]

def write_csv(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:  # BOM付き: Excelで文字化けしない
        w = csv.DictWriter(f, CSV_FIELDS, extrasaction="ignore"); w.writeheader()
        for r in rows:
            for d in r["results"]: w.writerow(r | d | {"decoder": d["name"]})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", default="decoder_report.json")
    ap.add_argument("--csv", help="デコーダーごとの結果をCSVでも出力")
    args = ap.parse_args()
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        pic = picture(Path(tmp) / "a.png")
        for info, qr in cases(pic):
            res = [asdict(d) | {"status": d.status} for d in decoders.diagnose(draw(qr), info["text"])]
            row = info | dict(results=res)
            cv = res[1]
            if not cv["match"]:
                ok = decoders.OpenCVDecoder()
                row["conditions"] = {k: ok.read(draw(qr, **c), info["text"]).status for k, c in CONDITIONS.items()}
                if not cv["detected"]: row["detects_with_finders_only"] = ok.read(only_finders(qr), info["text"]).detected
            rows.append(row)
    env = dict(python=platform.python_version(), os=platform.platform(), opencv=cv2.__version__,
               numpy=np.__version__, zxing=version("zxing-cpp"))
    report = dict(environment=env, by_version=summarize(rows, "v"), by_text=summarize(rows, "tag"),
                  by_mode=summarize(rows, "mode"), by_ecl=summarize(rows, "ecl"),
                  by_decoder=statistics(rows), cases=rows)
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    stat = {}
    for r in rows:
        k = r["results"][1]["status"]; stat[k] = stat.get(k, 0) + 1
    if args.csv: write_csv(args.csv, rows)
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(errors="replace")
    print(env); print("OpenCV:", stat)
    for name, g in report["by_decoder"].items(): print(name, g)
    for name in ("by_version", "by_text", "by_mode", "by_ecl"): print(name, report[name])

if __name__ == "__main__": main()
