"""文字・記号を下絵の濃淡画像にする"""
import os, sys
from functools import lru_cache
from PIL import Image

def ensure_qt():
    """CLIやテスト用にQtを用意する(GUIでは何もしない)"""
    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:
        # Windows/macOSのoffscreenはOSのフォントを拾えないので、画面のないLinuxだけ指定
        headless = sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
        global _app
        _app = QApplication(["piqode"] + (["-platform", "offscreen"] if headless else []))

@lru_cache(maxsize=16)
def layer(text, font, size, x, y, n, outline):
    """(文字部分のマスク, 縁取り込みのマスク)。どちらもn×nで255が文字"""
    ensure_qt()
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QFontDatabase, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QTransform
    # Windowsの標準(Yu Gothic UI)は線が細く欠けやすいので、メイリオを使う
    if not font and sys.platform == "win32" and "Meiryo" in QFontDatabase.families(): font = "Meiryo"
    f = QFont(font) if font else QFont()
    f.setPixelSize(200); f.setBold(True)
    metrics, path = QFontMetricsF(f), QPainterPath()
    for i, line in enumerate(text.strip("\n").split("\n")):
        path.addText(-metrics.horizontalAdvance(line) / 2, i * metrics.lineSpacing(), f, line)
    box = path.boundingRect()
    if box.isEmpty(): raise ValueError("描ける文字がありません(絵文字は未対応の場合があります)")
    k = min(n * size / box.width(), n * size / box.height())
    left, top = (n - box.width() * k) * x, (n - box.height() * k) * y
    path = QTransform().translate(left, top).scale(k, k).translate(-box.x(), -box.y()).map(path)

    def paint(width):
        q = QImage(n, n, QImage.Format_Grayscale8); q.fill(0)
        p = QPainter(q); p.setRenderHint(QPainter.Antialiasing)
        if width: p.strokePath(path, QPen(Qt.white, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.fillPath(path, Qt.white); p.end()
        return Image.frombytes("L", (n, n), bytes(q.constBits()), "raw", "L", q.bytesPerLine())

    return paint(0), paint(n * .06) if outline else None
