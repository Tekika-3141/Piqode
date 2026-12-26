"""下絵プレビューのQt部品。別スレッドで計算し、最新の結果だけ表示。"""
from dataclasses import replace
import numpy as np
from PySide6.QtCore import Qt, QThread, QTimer, Signal, QRectF
from PySide6.QtGui import QImage, QPainter, QPixmap, QColor
from PySide6.QtWidgets import QWidget, QLabel, QComboBox, QScrollArea, QHBoxLayout, QVBoxLayout, QSizePolicy
from qr_art import preview

GUIDE = "「画像を開く」で目標画像を選ぶと、生成前に白黒プレビューを表示します"

def qimage(rgb):
    return QImage(rgb.tobytes(), rgb.width, rgb.height, rgb.width * 3, QImage.Format_RGB888).copy()

class ModuleGrid(QWidget):
    """1モジュールを整数の実画素で描く(高DPIでも境界がぼやけない)。"""
    def __init__(self):
        super().__init__(); self.dark, self.fixed = None, 0
        self.setMinimumSize(200, 200); self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_dark(self, dark):
        self.dark = dark; self.resize_minimum(); self.update()

    def set_cell(self, px):
        self.fixed = px; self.resize_minimum(); self.update()

    def resize_minimum(self):
        side = 200 if self.dark is None or not self.fixed else max(200, len(self.dark) * self.fixed)
        self.setMinimumSize(side, side)

    def geometry_px(self):
        """(1モジュールの実画素数, 左端, 上端)。いずれも実画素。"""
        dpr, n = self.devicePixelRatioF(), len(self.dark)
        w, h = int(self.width() * dpr), int(self.height() * dpr)
        cell = max(1, min(w, h) // n)
        if self.fixed: cell = min(cell, max(1, round(self.fixed * dpr)))
        return cell, (w - n * cell) // 2, (h - n * cell) // 2

    def paintEvent(self, event):
        if self.dark is None: return
        dpr, n = self.devicePixelRatioF(), len(self.dark)
        cell, x, y = self.geometry_px()
        a = np.where(self.dark, 0, 255).astype(np.uint8).repeat(cell, 0).repeat(cell, 1)
        if cell >= 6:  # 境界線(小さい表示では省略)
            a[::cell, :] = 150; a[:, ::cell] = 150
        side = n * cell
        image = QImage(a.tobytes(), side, side, side, QImage.Format_Grayscale8).copy()
        image.setDevicePixelRatio(dpr)
        p = QPainter(self)
        # 枠は塗りで描く(線だと高DPIで端に食い込む)
        p.fillRect(QRectF((x - 1) / dpr, (y - 1) / dpr, (side + 2) / dpr, (side + 2) / dpr), QColor("gray"))
        p.drawImage(QRectF(x / dpr, y / dpr, side / dpr, side / dpr), image)

class Worker(QThread):
    done = Signal(object, object, str)  # request, Preview | None, error
    def __init__(self, request): super().__init__(); self.request = request
    def run(self):
        s, version, _ = self.request
        try: self.done.emit(self.request, preview.compute(s, version), "")
        except Exception as e: self.done.emit(self.request, None, str(e))

class PreviewPanel(QWidget):
    loaded = Signal(str)  # 新しい画像を表示できた

    def __init__(self):
        super().__init__()
        self.wanted = self.worker = self.current = None
        self.shown_path = ""
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(150); self.timer.timeout.connect(self.start)
        self.title = QLabel(GUIDE); self.title.setWordWrap(True)
        self.source = QLabel(); self.source.setAlignment(Qt.AlignCenter); self.source.setMinimumSize(160, 160)
        self.grid = ModuleGrid()
        self.cell = QComboBox()
        for label, px in (("全体", 0), ("4px", 4), ("8px", 8), ("12px", 12)): self.cell.addItem(label, px)
        self.cell.currentIndexChanged.connect(lambda: self.grid.set_cell(self.cell.currentData()))
        self.area = QScrollArea(); self.area.setWidgetResizable(True); self.area.setWidget(self.grid)
        head = QHBoxLayout(); head.addWidget(self.title, 1); head.addWidget(QLabel("1マス")); head.addWidget(self.cell)
        body = QHBoxLayout(); body.addWidget(self.source, 2); body.addWidget(self.area, 3)
        box = QVBoxLayout(self); box.addLayout(head); box.addLayout(body, 1)
        self.pixmap = None

    def request(self, settings, version=None, note=""):
        """設定変更のたびに呼ぶ。version指定で確定版。"""
        if not preview.engine.has_art(settings):
            self.wanted = None; self.timer.stop(); self.clear(GUIDE); self.shown_path = ""
            return
        if version is None:
            # 版の判定は軽いのでここで
            try: version, note = preview.preview_version(settings)
            except Exception as e:
                self.wanted = None; self.timer.stop(); self.clear(f"プレビューできません: {e}")
                return
        wanted = (replace(settings), version, note)
        if wanted == self.wanted and self.current == wanted: return
        self.wanted = wanted
        if self.current != wanted:
            old = self.current
            if old and old[1] == version and old[0].image == settings.image: self.title.setText("下絵を更新中…")  # 暗転を避ける
            else: self.clear("プレビューを更新中…")
        self.timer.start()

    def clear(self, message):
        self.current = self.pixmap = None
        self.title.setText(message); self.source.clear(); self.grid.set_dark(None)

    def busy(self):
        return self.timer.isActive() or self.worker is not None

    def start(self):
        if self.worker is not None or self.wanted is None: return  # 実行中なら後で最新を処理
        self.worker = Worker(self.wanted)
        self.worker.done.connect(self.show_result)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def finished(self):
        done, self.worker = self.worker.request, None
        if self.wanted is not None and self.wanted != done: self.start()

    def show_result(self, request, result, error):
        if request != self.wanted: return  # 古い結果は捨てる
        s, version, note = request
        if result is None:
            self.clear(f"プレビューできません: {error}"); self.current = request; self.shown_path = ""
            return
        self.current = request
        n = len(result.dark)
        extra = " / Standardでは画像は生成に使いません" if s.mode == "standard" else ""
        self.title.setText(f"下絵 Version {version}  {n}×{n}モジュール({note}){extra}\n"
                           "左: 元画像 / 右: 白黒の下絵(実際のQRは固定パターンとデータの制約で一部が変わります)")
        self.pixmap = QPixmap.fromImage(qimage(result.source)); self.fit_source()
        self.grid.set_dark(result.dark)
        if s.image != self.shown_path:
            self.shown_path = s.image; self.loaded.emit(s.image)

    def fit_source(self):
        if self.pixmap: self.source.setPixmap(self.pixmap.scaled(self.source.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event); self.fit_source()

    def shutdown(self):
        self.wanted = None; self.timer.stop()
        if self.worker: self.worker.wait()
