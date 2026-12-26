"""画像の使う範囲をドラッグで選ぶダイアログ"""
from PySide6.QtCore import Qt, QRect, QSize
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QRubberBand, QVBoxLayout

class Picker(QLabel):
    def __init__(self, image):
        super().__init__()
        im = image.copy(); im.thumbnail((800, 600))
        q = QImage(im.tobytes(), im.width, im.height, im.width * 3, QImage.Format_RGB888).copy()
        self.setPixmap(QPixmap.fromImage(q)); self.setFixedSize(q.size())
        self.band, self.start, self.rect_ = QRubberBand(QRubberBand.Rectangle, self), None, QRect()

    def mousePressEvent(self, e):
        self.start = e.position().toPoint(); self.rect_ = QRect()
        self.band.setGeometry(QRect(self.start, QSize())); self.band.show()

    def mouseMoveEvent(self, e):
        if self.start is None: return
        self.rect_ = QRect(self.start, e.position().toPoint()).normalized() & self.rect()
        self.band.setGeometry(self.rect_)

    def region(self):
        """ "x,y,幅,高さ"(0〜1)。小さすぎる枠は全体扱い"""
        r = self.rect_
        if r.width() < 8 or r.height() < 8: return ""
        w, h = self.width(), self.height()
        return f"{r.x()/w:.4f},{r.y()/h:.4f},{r.width()/w:.4f},{r.height()/h:.4f}"

def select_region(parent, image):
    """OKなら範囲の文字列、キャンセルならNone"""
    d = QDialog(parent); d.setWindowTitle("使う範囲を指定")
    box = QVBoxLayout(d); picker = Picker(image)
    box.addWidget(QLabel("ドラッグで枠を指定します。指定せずOKを押すと全体を使います。"))
    box.addWidget(picker, 0, Qt.AlignCenter)
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(d.accept); buttons.rejected.connect(d.reject); box.addWidget(buttons)
    return picker.region() if d.exec() == QDialog.Accepted else None
