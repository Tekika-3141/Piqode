"""画像処理・候補探索・検証・出力・プロジェクト保存"""
import json, os, re, unicodedata
from functools import lru_cache
from dataclasses import dataclass, asdict, replace
import numpy as np, cv2, zxingcpp
from PIL import Image, ImageOps, ImageFilter, ImageEnhance
from . import core, text_art

FORMATS = ("PNG", "JPEG", "MPO", "BMP", "WEBP", "GIF", "TIFF", "ICO", "TGA", "PPM", "PSD", "AVIF", "HEIF")
RAW = ("dng", "cr2", "cr3", "nef", "arw", "orf", "rw2", "raf")
EXTENSIONS = "svg png jpg jpeg jfif mpo bmp webp gif tif tiff ico tga ppm pgm pbm psd avif".split()
try:  # HEIC/HEIFは任意依存
    from pi_heif import register_heif_opener
    register_heif_opener(); EXTENSIONS += ["heic", "heif"]
except ImportError: pass
try:  # RAWは任意依存
    import rawpy
    EXTENSIONS += RAW
except ImportError: rawpy = None

def open_svg(path):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    text_art.ensure_qt()
    r = QSvgRenderer(str(path))
    if not r.isValid() or r.defaultSize().isEmpty(): raise ValueError("画像を読み込めません: SVGを解釈できません")
    size = r.defaultSize().scaled(2000, 2000, Qt.KeepAspectRatio)
    q = QImage(size, QImage.Format_RGBA8888); q.fill(0)
    p = QPainter(q); r.render(p); p.end()
    return Image.frombytes("RGBA", (q.width(), q.height()), bytes(q.constBits()))

def read_image(path):
    ext = os.path.splitext(path)[1].lower()[1:]
    if ext == "svg": return open_svg(path)
    if ext in RAW:
        if rawpy is None: raise ValueError("非対応の形式です: RAW(pip install rawpy が必要)")
        try:
            with rawpy.imread(path) as raw: return Image.fromarray(raw.postprocess(use_camera_wb=True))
        except rawpy.LibRawError as e: raise ValueError(f"画像を読み込めません: {e}")
    return ImageOps.exif_transpose(open_image(path))
NAMES = dict(region="使う範囲", fg="前景色", bg="背景色", print_mm="印刷サイズ(mm)")

@dataclass
class Settings:
    text: str = "https://example.com"
    image: str = ""
    mode: str = "art"          # standard / art / extreme
    version: int = 10
    ecl: str = "L"
    mask: int | None = None
    brightness: float = 1.0
    contrast: float = 1.0
    threshold: int = 128
    invert: bool = False
    crop: bool = True          # False: 全体を余白付きで収める
    zoom: float = 1.0
    image_x: float = 0.0       # 正で右へ
    image_y: float = 0.0       # 正で上へ
    edge: float = 2.0
    auto: bool = False
    max_version: int = 15
    candidates: int = 3
    keep_thin: bool = False
    scale: int = 8
    border: int = 4
    fg: str = "#000000"
    bg: str = "#ffffff"
    region: str = ""           # 使う範囲 "x,y,幅,高さ"(0〜1)。空は全体
    antialias: bool = False    # 4倍で縮小してから面平均
    kanji: bool = False        # 漢字モード(使える文章だけ)
    art_text: str = ""         # 絵として描く文字(格納はしない)
    art_font: str = ""         # フォント名。空は標準
    art_size: float = 0.75     # 文字が占める割合
    art_background: bool = True  # 文字の背景に画像を使う
    art_x: float = 0.0
    art_y: float = 0.0
    print_mm: float = 0.0      # 保存時の一辺の長さ。0は指定なし

RANGES = dict(version=(1, 40), brightness=(.2, 3), contrast=(.2, 3), threshold=(1, 254), zoom=(1, 8), image_x=(-1, 1),
    image_y=(-1, 1), edge=(0, 8), scale=(1, 40), border=(4, 20), max_version=(1, 40), candidates=(1, 10),
    print_mm=(0, 1000), art_size=(0.2, 1), art_x=(-1, 1), art_y=(-1, 1))
CHOICES = dict(mode=["standard", "art", "extreme"], ecl=list("LMQH"), mask=[None, *range(8)])

class Cancelled(Exception): pass

def check(s):
    for k, default in asdict(Settings()).items():
        v = getattr(s, k)
        if k in CHOICES: ok = v in CHOICES[k] and not isinstance(v, (bool, float))
        elif isinstance(default, float): ok = type(v) in (int, float)
        else: ok = type(v) is type(default)
        if ok and k in RANGES: ok = RANGES[k][0] <= v <= RANGES[k][1]
        if ok and k in ("fg", "bg"): ok = bool(re.fullmatch("#[0-9a-fA-F]{6}", v))
        if not ok: raise ValueError(f"「{NAMES.get(k, k)}」の値が正しくありません: {v!r}")
    if not s.text: raise ValueError("文章が空です")

def open_image(path):
    try:
        im = Image.open(path)
        if im.format not in FORMATS: raise ValueError(f"非対応の形式です: {im.format}")
        im.load()
    except (OSError, Image.DecompressionBombError) as e: raise ValueError(f"画像を読み込めません: {e}")
    return im

def stamp(path):
    try: st = os.stat(path)
    except OSError as e: raise ValueError(f"画像を読み込めません: {e}")
    return str(path), st.st_mtime_ns, st.st_size

@lru_cache(maxsize=3)
def _rgb(key):
    im = read_image(key[0])
    if im.mode[0] in "IF":  # 16/32bitは8bit化(白飛び防止)
        a = np.array(im, float)
        top = 65535 if im.mode.startswith("I;16") else max(a.max(), 1)
        if top > 255 or (im.mode == "F" and top <= 1): a *= 255 / (1 if top <= 0 else top)
        im = Image.fromarray(a.clip(0, 255).round().astype(np.uint8))
    im = im.convert("RGBA")
    return Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")

def load_rgb(path):
    """向き・透過・深度を整えた画像(キャッシュ共有、変更禁止)"""
    return _rgb(stamp(path))

@lru_cache(maxsize=3)
def _enhanced(key, brightness, contrast, region):
    im = _rgb(key)
    if region:
        x, y, w, h = parse_region(region)
        left, top = min(int(x * im.width), im.width - 1), min(int(y * im.height), im.height - 1)
        im = im.crop((left, top, max(left + 1, round((x + w) * im.width)), max(top + 1, round((y + h) * im.height))))
    im = ImageOps.autocontrast(im.convert("L"))
    return ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(brightness)).enhance(contrast)

def parse_region(text):
    if not text: return None
    try:
        x, y, w, h = map(float, text.split(","))
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 - x + 1e-6 and 0 < h <= 1 - y + 1e-6): raise ValueError
    except ValueError: raise ValueError(f"「使う範囲」の値が正しくありません: {text!r}")
    return x, y, w, h

def effective(s):
    """文字の背景に画像を使わない指定を反映する"""
    return replace(s, image="") if s.image and s.art_text.strip() and not s.art_background else s

def has_art(s):
    """下絵(画像か文字)があるか"""
    return bool(s.image or s.art_text.strip())

def _text_pos(s):
    return (1 + s.art_x) / 2, (1 - s.art_y) / 2

def target_gray(s, n):
    s = effective(s)
    if s.image: im = _image_gray(s, n)
    else: im = Image.new("L", (n, n), 255)
    if s.art_text.strip():
        ink, halo = text_art.layer(s.art_text, s.art_font, s.art_size, *_text_pos(s), n, bool(s.image))
        if halo: im.paste(255, (0, 0), halo)  # 画像の上では白い縁を付ける
        im.paste(0, (0, 0), ink)
    if s.invert: im = ImageOps.invert(im)
    return im

def _image_gray(s, n):
    im = _enhanced(stamp(s.image), s.brightness, s.contrast, s.region)
    out = n
    if s.antialias: n *= 4
    if s.crop:
        w = min(im.size) / s.zoom
        x, y = (im.width - w) * (1 - s.image_x) / 2, (im.height - w) * (1 + s.image_y) / 2
        im = im.resize((n, n), Image.LANCZOS, box=(x, y, x+w, y+w))
    else:
        im = ImageOps.pad(im, (n, n), color=255)
    if s.antialias: im = im.resize((out, out), Image.BOX)
    return im

def target(s, size):
    im = target_gray(s, size * 4)
    small = np.array(im.resize((size, size), Image.BOX), float)
    edge = np.array(im.filter(ImageFilter.FIND_EDGES).resize((size, size), Image.BOX), float)
    weight = np.abs(small - s.threshold) / 128 + s.edge * edge / max(edge.max(), 1)
    dark = small < s.threshold
    if s.keep_thin:  # マスの25%以上が暗ければ暗にする
        ink = im.point(lambda p: 255 if p < s.threshold else 0).resize((size, size), Image.BOX)
        dark |= np.array(ink) >= 64
    if s.art_text.strip():  # 文字とその周囲を優先して合わせる(ずれは白地へ逃がす)
        ink = text_art.layer(s.art_text, s.art_font, s.art_size, *_text_pos(s), size, False)[0]
        near = np.array(ink.filter(ImageFilter.MaxFilter(3))) >= 64
        weight = np.where(near, weight * 6, weight)
    return dark, weight

def contour(m, dark, area):
    """暗部境界のF値(1マスのずれ許容)"""
    def border(a):
        p = np.pad(a, 1, mode="edge")
        return a & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    def grow(a):
        p = np.pad(a, 1)
        return np.any([p[y:y+a.shape[0], x:x+a.shape[1]] for y in range(3) for x in range(3)], axis=0)
    a, b = border(m) & area, border(dark) & area
    if not a.any() or not b.any(): return float(a.any() == b.any())
    p, r = (a & grow(b)).sum() / a.sum(), (b & grow(a)).sum() / b.sum()
    return float(2 * p * r / max(p + r, 1e-9))

def detail(s, size):
    """この格子数で元画像(切り抜き後の原寸)をどれだけ表せるか。0〜1"""
    s = replace(effective(s), antialias=False)
    side = max(min(_enhanced(stamp(s.image), s.brightness, s.contrast, s.region).size), size) if s.image else max(size * 8, 512)
    full = target_gray(s, side)
    low = full.resize((size, size), Image.BOX).resize(full.size, Image.NEAREST)
    return float(1 - np.abs(np.array(full, float) - np.array(low, float)).mean() / 255)

def robustness(img, text):
    """縮小(約360px幅)とぼかしを加えた画像での復号成功率(2デコーダー)"""
    w = min(img.width, 360)
    bad = img.convert("RGB").resize((w, w), Image.BILINEAR).filter(ImageFilter.GaussianBlur(0.6))
    return sum(validate(bad, text).values()) / 2

def metrics(qr, dark, weight):
    m = core.matrix(qr)
    area = np.zeros(m.shape, bool)
    for x, y in core.positions(qr): area[y, x] = True
    def pairs(a):  # 両側とも評価対象の隣接ペアだけ
        return np.concatenate([(a[:, 1:] != a[:, :-1])[area[:, 1:] & area[:, :-1]],
                               (a[1:] != a[:-1])[area[1:] & area[:-1]]])
    a, b = pairs(m), pairs(dark)
    return dict(weighted=float(((m == dark) * weight)[area].sum() / max(weight[area].sum(), 1e-9)),
                pixel=float((m == dark)[area].mean()),
                edge=float(2 * (a & b).sum() / max(a.sum() + b.sum(), 1)),
                contour=contour(m, dark, area),
                occlusion=float(weight[~area & (m != dark)].sum() / max(weight.sum(), 1e-9)))

def render(qr, s):
    border = max(4, s.border)
    a = np.pad(core.matrix(qr), border)
    rgb = np.where(a[..., None], Image.new("RGB", (1, 1), s.fg).getpixel((0, 0)),
                   Image.new("RGB", (1, 1), s.bg).getpixel((0, 0))).astype(np.uint8)
    return Image.fromarray(rgb).resize((a.shape[0] * s.scale,) * 2, Image.NEAREST)

def validate(img, text):
    z = any(r.text == text for r in zxingcpp.read_barcodes(img))
    try: c = cv2.QRCodeDetector().detectAndDecode(np.array(img.convert("L")))[0] == text
    except (cv2.error, UnicodeDecodeError): c = False  # OpenCV内部の失敗は読取失敗扱い
    return {"ZXing": z, "OpenCV": c}

def color_warnings(s):
    def lum(c):
        v = [int(c[i:i+2], 16) / 255 for i in (1, 3, 5)]
        return sum(k * (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for k, x in zip((.2126, .7152, .0722), v))
    f, b = lum(s.fg), lum(s.bg)
    ratio, out = (max(f, b) + .05) / (min(f, b) + .05), []
    if ratio < 4: out.append(f"模様と背景の明暗差が小さいため、読めない可能性があります(コントラスト比 {ratio:.2f})")
    if f > b: out.append("白黒が反転した配色は、読めないアプリがあります")
    return out

def ssim(a, b, win=7):
    """同じ大きさの濃淡画像の構造的類似度(一様窓の平均SSIM)"""
    v = lambda x: np.lib.stride_tricks.sliding_window_view(np.asarray(x, float), (win, win))
    a, b = v(a), v(b)
    ma, mb = a.mean((-1, -2)), b.mean((-1, -2))
    cov = (a * b).mean((-1, -2)) - ma * mb
    c1, c2 = (.01 * 255) ** 2, (.03 * 255) ** 2
    return float(np.mean((2*ma*mb + c1) * (2*cov + c2) / ((ma*ma + mb*mb + c1) * (a.var((-1, -2)) + b.var((-1, -2)) + c2))))

def text_version(s):
    """文字が読める形になる最小版の目安(全角12マス・半角7マス、1行13マス)"""
    lines = s.art_text.strip("\n").split("\n")
    width = max(sum(12 if unicodedata.east_asian_width(c) in "WFA" else 7 for c in line) for line in lines)
    need = max(width, 13 * len(lines)) / s.art_size
    return min(40, max(1, int(np.ceil((need - 17) / 4))))

def versions(s, ecl):
    s = replace(s, text=core.prepare(s.text, s.kanji))
    vmin = core.min_version(s.text, ecl)
    if not s.auto:
        if s.version < vmin: raise ValueError(f"v{s.version}には入りません。v{vmin}以上にするか、バージョンの自動選択をオンにしてください")
        return vmin, [s.version]
    if s.mode == "standard": return vmin, [vmin]
    low, high = max(vmin, 5), max(vmin, s.max_version)
    if s.art_text.strip(): low = max(low, min(text_version(s), high))
    n = s.candidates + (2 if s.mode == "extreme" else 0)
    return vmin, sorted({int(round(v)) for v in np.linspace(min(low, high), high, n)})

def rank(c, vmin, auto):
    sc = c["score"]
    if not sc: return (sum(c["checks"].values()), c["robust"])
    similar = .4*sc["weighted"] + .2*sc["pixel"] + .2*sc["edge"] + .2*sc["contour"]
    total = similar * (1 - sc["occlusion"]) * c["detail"] + .15 * c["robust"] - (.002 * (c["v"] - vmin) if auto else 0)
    return (sum(c["checks"].values()), total)

def generate(s, progress=lambda done, total, message: None, cancelled=lambda: False):
    check(s)
    if s.mode != "standard" and not has_art(s): raise ValueError("画像か、絵にする文字を指定してください")
    if s.fg.lower() == s.bg.lower(): raise ValueError("前景色と背景色が同じです")
    parse_region(s.region)
    s = effective(s)
    s = replace(s, text=core.prepare(s.text, s.kanji))
    source = None
    if s.art_text.strip(): source = target_gray(s, 800).convert("RGB")
    elif s.image:
        source = load_rgb(s.image).copy(); source.thumbnail((1600, 1600))
    ecl = core.ECL[s.ecl]
    vmin, vers = versions(s, ecl)
    std = s.mode == "standard"
    edges = [s.edge, min(8, s.edge * 2)] if s.mode == "extreme" else [s.edge]
    masks = [s.mask] if std or s.mask is not None else list(range(8))
    top = min(2, len(vers))
    total = 1 if std else len(vers) + top * len(masks) * len(edges)
    done, cache, targets, details = 0, {}, {}, {}

    def tick():
        if cancelled(): raise Cancelled

    def run(v, m, e, stage):
        nonlocal done
        tick()
        progress(done, total, f"{stage}: v{v} mask {'自動' if m is None else m}")
        if (v, m, e) not in cache:
            if (v, e) not in targets and has_art(s): targets[v, e] = target(replace(s, edge=e), 17 + 4*v)
            qr = core.standard(s.text, v, ecl, m) if std else core.build(core.header(s.text, v, ecl), v, ecl, m, *targets[v, e], tick)
            tick()
            img = render(qr, s)
            checks = validate(img, s.text)
            if has_art(s) and v not in details: details[v] = detail(s, qr.get_size())
            score = metrics(qr, *target(s, qr.get_size())) if has_art(s) else None
            c = dict(v=v, qr=qr, image=img, checks=checks, score=score, detail=details.get(v),
                     robust=robustness(img, s.text) if any(checks.values()) else 0)
            c["key"] = rank(c, vmin, s.auto)
            cache[v, m, e] = c
        done += 1
        return cache[v, m, e]

    if std: run(vers[0], s.mask, s.edge, "生成")
    else:
        coarse = [run(v, masks[0], s.edge, "粗探索") for v in vers]
        for c in sorted(coarse, key=lambda c: c["key"], reverse=True)[:top]:
            for e in edges:
                for m in masks: run(c["v"], m, e, "詳細探索")
    if not any(all(c["checks"].values()) for c in cache.values()):
        # 片方でしか読めないときは、残りのマスクと近い版も試す(最大32件)
        near = [v + d for d in (1, -1, 2, -2) for v in vers if min(vers) <= v + d <= max(vmin, s.max_version)] if s.auto and not std else []
        extra = [(v, m) for v in dict.fromkeys(vers + near) for m in (range(8) if s.mask is None else [s.mask])
                 if (v, m, s.edge) not in cache][:32]
        total = done + len(extra)
        for v, m in extra:
            if all(run(v, m, s.edge, "追加の探索")["checks"].values()): break
    tick()
    passed = [c for c in cache.values() if any(c["checks"].values())]
    if not passed: raise ValueError("読み取れる候補がありません(配色やバージョンを変えてください)")
    best = max(passed, key=lambda c: c["key"])
    progress(total, total, "完了")
    qr, v = best["qr"], best["v"]
    used, cap = core.used_bits(s.text, v), core.QrCode._get_num_data_codewords(v, ecl) * 8
    reason = ("手動指定" if not s.auto else "データが入る最小版" if std else
              f"候補{vers}を粗探索し上位{top}版を詳細探索。両デコーダー成功を優先し総合点 {best['key'][1]:.3f} が最大")
    stats = {name: sum(f(c["checks"]) for c in cache.values()) for name, f in
             [("ZXing", lambda k: k["ZXing"]), ("OpenCV", lambda k: k["OpenCV"]), ("両方", lambda k: all(k.values()))]}
    best.update(min_version=vmin, stats=stats, evaluated=len(cache))
    best["info"] = (f"v{v} (最小v{vmin}) {s.ecl} 使用 {used}/{cap}bit ({used/cap:.0%}) 評価{len(cache)}件\n{reason}\n"
                    f"成功数 {stats} / 劣化画像の復号率 {best['robust']:.0%}")
    best["normal"] = render(core.standard(s.text, v, ecl, s.mask), s)
    best.update(source=source, warnings=color_warnings(s), text=s.text, ssim=None)
    if not std and s.art_text.strip() and v < text_version(s):
        best["warnings"].append(f"文字が細かすぎて読みにくいかもしれません(バージョン{text_version(s)}以上が目安です)")
    if std and s.art_text.strip(): best["warnings"].append("通常のQRでは「絵にする文字」は使われません。作り方をアートにしてください")
    if has_art(s):
        best["ssim"] = ssim(target_gray(s, qr.get_size()), np.where(core.matrix(qr), 0, 255))
    return best

def save_image(r, s, path):
    """拡張子に応じて保存する(拡張子なしはPNG)。保存先を返す"""
    path = str(path)
    ext = os.path.splitext(path)[1].lower()
    if not ext: path, ext = path + ".png", ".png"
    if ext == ".svg":
        with open(path, "w", encoding="utf-8") as f: f.write(svg(r["qr"], s))
        return path
    if ext not in (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff", ".pdf"):
        raise ValueError(f"保存できない形式です: {ext}")
    opts = dict(quality=95) if ext in (".jpg", ".jpeg") else dict(lossless=True) if ext == ".webp" else {}
    if s.print_mm:
        dpi = r["image"].width * 25.4 / s.print_mm
        opts["resolution" if ext == ".pdf" else "dpi"] = dpi if ext == ".pdf" else (dpi, dpi)
    r["image"].save(path, **opts)
    return path

def svg(qr, s):
    check(s)
    border = max(4, s.border)
    n = qr.get_size() + 2 * border
    d = "".join(f"M{x+border},{y+border}h1v1h-1z" for y in range(qr.get_size())
                for x in range(qr.get_size()) if qr.get_module(x, y))
    size = f"{s.print_mm}mm" if s.print_mm else n * s.scale
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{size}" height="{size}" shape-rendering="crispEdges">'
            f'<rect width="{n}" height="{n}" fill="{s.bg}"/><path d="{d}" fill="{s.fg}"/></svg>')

PROJECT = dict(format="piqode-project", format_version=1)  # Web版と共通(docs/PROJECT_FORMAT.md)

def save_project(s, path):
    with open(path, "w", encoding="utf-8") as f: json.dump({**PROJECT, **asdict(s)}, f, ensure_ascii=False, indent=2)

def load_project(path):
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data, dict): raise ValueError("プロジェクトの形式が不正です")
    if "dx" in data or "dy" in data:  # 旧座標(0〜1、左上基準)を変換
        data["image_x"], data["image_y"] = 1 - 2 * data.pop("dx", .5), 2 * data.pop("dy", .5) - 1
        if "art_x" in data: data["art_x"] = 2 * data["art_x"] - 1
        if "art_y" in data: data["art_y"] = 1 - 2 * data["art_y"]
    if "format" in data:  # 形式の指定がないものは旧形式
        if data.pop("format") not in (PROJECT["format"], "qr-art-project") or data.pop("format_version", None) != 1:
            raise ValueError("この版では読めないプロジェクト形式です")
        data = {k: v for k, v in data.items() if k in Settings.__dataclass_fields__}
    s = Settings(**data); check(s)
    return s
