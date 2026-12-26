"""下絵プレビューの計算(GUI非依存)。本番と同じ engine.target() を使い、独自の前処理はしない。"""
import os
from collections import OrderedDict
from dataclasses import dataclass
from PIL import Image
from . import core, engine

# 白黒判定に効く設定(edgeは重みのみ)
IMAGE_FIELDS = ("image", "brightness", "contrast", "threshold", "invert", "crop", "zoom", "image_x", "image_y", "keep_thin",
                "region", "antialias",
                "art_text", "art_font", "art_size", "art_x", "art_y", "art_background")

def module_count(version):
    if not 1 <= version <= 40: raise ValueError(f"Versionは1〜40です: {version}")
    return 21 + 4 * (version - 1)

def preview_version(s):
    """生成前に出すVersionと説明(自動は暫定値)。"""
    if not s.auto: return s.version, "手動指定"
    try: _, candidates = engine.versions(s, core.ECL[s.ecl])
    except ValueError as e: return s.version, f"暫定(候補を決められません: {e})"
    if s.mode == "standard": return candidates[0], "データが入る最小版"
    return candidates[-1], f"暫定: 自動候補 {candidates} の最大版"

@dataclass
class Preview:
    version: int
    dark: object          # N×N の bool 配列。本番の目標と同じもの
    source: Image.Image   # 比較表示用の元画像(縮小)

_cache = OrderedDict()

def compute(s, version):
    s = engine.effective(s)
    n = module_count(version)
    try: stat = os.stat(s.image) if s.image else None
    except OSError as e: raise ValueError(f"画像を読み込めません: {e}")
    key = (version, stat and (stat.st_mtime_ns, stat.st_size), *(getattr(s, f) for f in IMAGE_FIELDS))
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    dark = engine.target(s, n)[0]
    src = engine.load_rgb(s.image).copy() if s.image and not s.art_text.strip() else engine.target_gray(s, 600).convert("RGB")
    src.thumbnail((600, 600))
    result = _cache[key] = Preview(version, dark, src)
    while len(_cache) > 8: _cache.popitem(last=False)
    return result
