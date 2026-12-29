import hashlib, sys, time
from pathlib import Path
from dataclasses import asdict, replace
from PySide6.QtCore import Qt, QThread, Signal, QEvent, QTimer, QSettings
from PySide6.QtGui import QIcon, QPixmap, QImage, QColor, QFontDatabase, QKeySequence, QShortcut
from PySide6.QtWidgets import *
from PIL import Image, ImageOps
from qr_art import engine, decoders, spec
from qr_art.engine import RANGES, CHOICES
from region_dialog import select_region
from preview_widget import PreviewPanel

class Worker(QThread):
    progress = Signal(int, int, str); done = Signal(object); failed = Signal(str); stopped = Signal()
    def __init__(self, s): super().__init__(); self.s = s
    def run(self):
        try:
            r = engine.generate(self.s, self.progress.emit, self.isInterruptionRequested)
            r["diagnosis"] = decoders.diagnose(r["image"], self.s.text)
            self.done.emit(r)
        except engine.Cancelled: self.stopped.emit()
        except (OSError, ValueError) as e: self.failed.emit(str(e))
        except Exception as e: self.failed.emit(f"想定外のエラーです({type(e).__name__}: {e})")

LABELS = dict(text="文章・URL", kanji="漢字モード", ecl="誤り訂正レベル", mode="モード", image="画像", region="使用範囲",
    art_text="文字", art_background="背景に画像を使用", art_font="フォント", art_size="文字の大きさ", art_x="文字のX座標", art_y="文字のY座標",
    crop="正方形に切り抜く", zoom="拡大率", image_x="画像のX座標", image_y="画像のY座標", brightness="明るさ", contrast="コントラスト",
    threshold="白黒のしきい値", invert="白黒反転", antialias="アンチエイリアス", keep_thin="細い線を残す", edge="輪郭の強調",
    auto="バージョンを自動選択", version="バージョン", max_version="自動選択の上限", candidates="比較する数", mask="マスクパターン(自動を推奨)",
    scale="1マスのサイズ(px)", border="余白(マス)", fg="前景色", bg="背景色", print_mm="印刷サイズ(mm)")
SECTIONS = {"格納するデータ": "text kanji ecl", "見た目": "mode image region", "文字を描画": "art_text art_background art_font art_size art_x art_y",
            "画像の調整": "crop zoom image_x image_y brightness contrast threshold invert antialias keep_thin edge",
            "QRコード": "auto version max_version candidates mask", "出力": "scale border fg bg print_mm"}
CHOICE_TEXT = {None: "自動", "standard": "通常", "art": "アート", "extreme": "アート(高精細)",
               "L": "L(絵が出やすい)", "M": "M(標準)", "Q": "Q(汚れに強い)", "H": "H(最も強い)"}
class TextBox(QPlainTextEdit):
    """1行から始まり、内容に合わせて伸びる入力欄"""
    def __init__(self):
        super().__init__(); self.setTabChangesFocus(True)
        self.setAcceptDrops(False); self.viewport().setAcceptDrops(False)
        self.textChanged.connect(self.fit); self.fit()
    def text(self): return self.toPlainText()
    def setText(self, value): self.setPlainText(value)
    def fit(self):
        lines = min(max(int(self.document().size().height()), 1), 8)  # 9行目からはスクロール
        self.setFixedHeight(lines * self.fontMetrics().lineSpacing() + int(2 * self.document().documentMargin()) + 2 * self.frameWidth() + 2)
    def resizeEvent(self, event):
        super().resizeEvent(event); self.fit()

BASIC = {"text", "image", "mode", "art_text", "art_background"}  # 常に表示する項目

class FontBox(QComboBox):
    """OSのフォント一覧(空文字は標準)"""
    def __init__(self):
        super().__init__(); self.addItem("標準", "")
        for name in QFontDatabase.families(): self.addItem(name, name)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    def text(self): return self.currentData()
    def setText(self, value):
        if self.findData(value) < 0: self.addItem(f"{value}(未インストール)", value)
        self.setCurrentIndex(self.findData(value))

class Window(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle("Piqode"); self.resize(1000, 700)
        self.setStyleSheet("QGroupBox { margin-top: 22px; font-weight: bold; } QGroupBox::title { subcontrol-origin: margin; left: 4px; } QGroupBox * { font-weight: normal; } QPushButton { padding: 6px 14px; }")
        self.w, self.result, self.worker = {}, None, None
        for k, v in asdict(engine.Settings()).items():
            if k in CHOICES:
                w = QComboBox()
                for c in CHOICES[k]: w.addItem(CHOICE_TEXT.get(c, str(c)), c)
            elif isinstance(v, bool): w = QCheckBox()
            elif k in RANGES:
                w = QSpinBox() if isinstance(v, int) else QDoubleSpinBox()
                w.setRange(*RANGES[k]); w.setSingleStep(1 if isinstance(v, int) else .1)
            elif k == "art_font": w = FontBox()
            else: w = TextBox() if k in ("text", "art_text") else QLineEdit()
            self.w[k] = w
        self.w["print_mm"].setSpecialValueText("指定なし"); self.w["image_x"].setSingleStep(.05); self.w["image_y"].setSingleStep(.05)
        self.apply(engine.Settings())
        self.buttons = []
        def button(text, fn):
            b = QPushButton(text); b.clicked.connect(fn); self.buttons.append(b); return b
        sections = QWidget(); column = QVBoxLayout(sections); column.setContentsMargins(4, 0, 12, 8); column.setSpacing(16)
        self.advanced = QCheckBox("詳細設定を表示"); column.addWidget(self.advanced); self.rows, self.groups = [], []
        for title, keys in SECTIONS.items():
            group = QGroupBox(title); form = QFormLayout(group)
            form.setContentsMargins(16, 16, 16, 16); form.setVerticalSpacing(12); form.setHorizontalSpacing(16)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            for k in keys.split():
                if k == "image":
                    line = QHBoxLayout(); line.addWidget(self.w[k], 1); line.addWidget(button("開く…", self.open_image)); line.addWidget(button("貼り付け", self.paste))
                    form.addRow(LABELS[k], line)
                elif k == "region":
                    line = QHBoxLayout(); line.addWidget(self.w[k], 1); line.addWidget(button("範囲を選択…", self.pick_region))
                    form.addRow(LABELS[k], line)
                elif k in ("fg", "bg"):
                    line = QHBoxLayout(); line.addWidget(self.w[k], 1); line.addWidget(button("選択…", lambda _=False, k=k: self.pick_color(k)))
                    form.addRow(LABELS[k], line)
                else: form.addRow(LABELS[k], self.w[k])
                field = line if k in ("image", "region", "fg", "bg") else self.w[k]
                form.labelForField(field).setMinimumWidth(110)
                if k not in BASIC: self.rows.append((form, field))
            column.addWidget(group)
            if not BASIC & set(keys.split()): self.groups.append(group)
        column.addStretch()
        scroll = QScrollArea(); scroll.setWidget(sections); scroll.setWidgetResizable(True)
        # ボタンと進捗は常時表示
        left = QWidget(); box = QVBoxLayout(left); box.setContentsMargins(0, 0, 8, 0); box.setSpacing(10); box.addWidget(scroll, 1)
        self.bar = QProgressBar(); self.bar.setAlignment(Qt.AlignCenter); self.bar.setMinimumHeight(22); self.idle_bar("待機中")
        box.addWidget(self.bar)
        self.run_button = button("生成", self.generate); self.run_button.setMinimumHeight(36)
        font = self.run_button.font(); font.setBold(True); self.run_button.setFont(font)
        self.cancel_button = button("キャンセル", self.cancel); self.cancel_button.setMinimumHeight(36)
        row1 = QHBoxLayout(); row1.addWidget(self.run_button, 2); row1.addWidget(self.cancel_button, 1); box.addLayout(row1)
        self.export_button = button("画像を保存…", self.export);         self.copy_button = QPushButton("QRをコピー"); self.copy_button.clicked.connect(self.copy); self.copy_button.setEnabled(False)
        out = QHBoxLayout(); out.addWidget(self.export_button, 2); out.addWidget(self.copy_button, 1); box.addLayout(out)
        row2 = QHBoxLayout()
        for text, fn in (("設定を保存…", self.save), ("設定を読込…", self.load), ("リセット", lambda: self.apply(engine.Settings()))):
            row2.addWidget(button(text, fn))
        box.addLayout(row2)
        self.cancel_button.setEnabled(False); self.export_button.setEnabled(False)
        self.view = QLabel("画像を開いて「生成」"); self.view.setAlignment(Qt.AlignCenter); self.view.setMinimumSize(300, 300)
        right = QVBoxLayout(); right.setContentsMargins(8, 0, 0, 0); right.setSpacing(12); top = QHBoxLayout()
        self.kind = QComboBox(); self.kind.addItems(["アート", "通常のQR", "元画像", "比較"])
        self.zoom = QComboBox(); self.zoom.addItems(["全体", "50%", "100%", "200%", "400%"])
        for text, c in (("表示", self.kind), ("拡大率", self.zoom)):
            top.addWidget(QLabel(text)); top.addWidget(c); c.currentIndexChanged.connect(self.redraw)
        top.addStretch()
        self.area = QScrollArea(); self.area.setWidget(self.view); self.area.setWidgetResizable(True)
        self.info = QLabel(); self.info.setWordWrap(True); self.info.setContentsMargins(4, 0, 4, 4)
        result_tab = QWidget(); tab_box = QVBoxLayout(result_tab); tab_box.setContentsMargins(12, 12, 12, 12); tab_box.setSpacing(12); tab_box.addLayout(top); tab_box.addWidget(self.area, 1)
        self.preview = PreviewPanel()
        self.tabs = QTabWidget(); self.tabs.addTab(result_tab, "生成結果"); self.tabs.addTab(self.preview, "プレビュー")
        right.addWidget(self.tabs, 1); self.info.setTextInteractionFlags(Qt.TextSelectableByMouse); self.info.setAlignment(Qt.AlignTop)
        log = QScrollArea(); log.setWidget(self.info); log.setWidgetResizable(True); log.setMinimumHeight(140); log.setMaximumHeight(300)
        right.addWidget(log)
        self.w["auto"].toggled.connect(lambda on: self.w["version"].setEnabled(not on))
        self.w["version"].setEnabled(not self.w["auto"].isChecked())
        panel = QWidget(); panel.setLayout(right)
        split = QSplitter(); split.setContentsMargins(12, 12, 12, 12); split.setHandleWidth(10); split.addWidget(left); split.addWidget(panel); split.setChildrenCollapsible(False)
        left.setMinimumWidth(390); split.setStretchFactor(1, 1); split.setSizes([420, 780])
        self.setCentralWidget(split); self.resize(1200, 800)
        for w in self.w.values():
            signal = (w.currentIndexChanged if isinstance(w, QComboBox) else w.toggled if isinstance(w, QCheckBox)
                      else w.textChanged if isinstance(w, (QLineEdit, TextBox)) else w.valueChanged)
            signal.connect(self.update_preview)
        self.preview.loaded.connect(lambda _: None if self.result else self.tabs.setCurrentWidget(self.preview))
        self.hold = QTimer(self); self.hold.setSingleShot(True); self.hold.setInterval(400)
        self.hold.timeout.connect(self.update_preview)
        self.split, self.store = split, QSettings("Tekika-3141", "Piqode")
        self.advanced.toggled.connect(self.show_advanced)
        self.advanced.setChecked(self.store.value("advanced", False, type=bool)); self.show_advanced(self.advanced.isChecked())
        if self.store.value("geometry"): self.restoreGeometry(self.store.value("geometry"))
        if self.store.value("split"): split.restoreState(self.store.value("split"))
        self.setWindowIcon(QIcon(str(Path(__file__).parent / "assets" / "piqode.ico")))
        self.setAcceptDrops(True); self.w["image"].setAcceptDrops(False); self.drag = None
        QShortcut(QKeySequence("Ctrl+Shift+V"), self, self.paste)
        for target in (self.preview.grid, self.preview.source):
            target.installEventFilter(self); target.setToolTip("ドラッグで移動、ホイールで拡大")
        self.tabs.currentChanged.connect(lambda i: self.redraw() if i == 0 else None)

    def show_advanced(self, on):
        for form, field in self.rows: form.setRowVisible(field, on)
        for group in self.groups: group.setVisible(on)

    def set_image(self, path):
        self.w["image"].setText(path); self.update_preview(); self.tabs.setCurrentWidget(self.preview)

    def dragEnterEvent(self, e):
        if self.w["image"].isEnabled() and any(u.isLocalFile() for u in e.mimeData().urls()): e.acceptProposedAction()

    def dropEvent(self, e):
        self.set_image(next(u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()))

    def paste(self):
        if not self.w["image"].isEnabled(): return
        data = QApplication.clipboard().mimeData()
        files = [u.toLocalFile() for u in data.urls() if u.isLocalFile()]
        if files: return self.set_image(files[0])
        image = QApplication.clipboard().image()
        if image.isNull(): return self.idle_bar("クリップボードに画像がありません")
        folder = Path.home() / ".piqode"  # 設定JSONから再読込できるよう残す
        digest = hashlib.sha1(bytes(image.constBits())).hexdigest()[:12]
        path = folder / f"clipboard_{digest}.png"
        try: folder.mkdir(exist_ok=True); ok = image.save(str(path))
        except OSError: ok = False
        if ok: self.set_image(str(path))
        else: QMessageBox.warning(self, "エラー", "貼り付けた画像を保存できません")

    def copy(self):
        im = self.result[0]["image"].convert("RGB")
        QApplication.clipboard().setImage(QImage(im.tobytes(), im.width, im.height, im.width * 3, QImage.Format_RGB888).copy())

    def pick_region(self):
        try: image = engine.load_rgb(self.w["image"].text())
        except ValueError as e: return QMessageBox.warning(self, "エラー", str(e))
        region = select_region(self, image)
        if region is not None: self.w["region"].setText(region)

    def pick_color(self, key):
        c = QColorDialog.getColor(QColor(self.w[key].text()), self, LABELS[key])
        if c.isValid(): self.w[key].setText(c.name())

    def eventFilter(self, obj, e):
        if self.w["crop"].isChecked() and self.w["image"].isEnabled() and self.w["image"].text():
            kind = e.type()
            if kind == QEvent.Wheel:
                self.hold.start(); self.w["zoom"].setValue(self.w["zoom"].value() * (1.1 if e.angleDelta().y() > 0 else 1 / 1.1)); return True
            if kind == QEvent.MouseButtonPress and e.button() == Qt.LeftButton: self.drag = e.globalPosition(); return True
            if kind == QEvent.MouseButtonRelease and self.drag is not None: self.drag = None; self.update_preview(); return True
            if kind == QEvent.MouseMove and self.drag is not None:
                d = e.globalPosition() - self.drag
                moved = False
                for key, delta, size in (("image_x", d.x(), obj.width()), ("image_y", -d.y(), obj.height())):
                    step = round(2 * delta / max(size, 1), 2)
                    if step: self.w[key].setValue(self.w[key].value() + step); moved = True
                if moved: self.drag = e.globalPosition()
                return True
        return super().eventFilter(obj, e)

    def update_preview(self, *_):
        if self.drag is not None or self.hold.isActive(): return  # 操作が終わってから描き直す
        s = self.settings()
        if self.result:  # 古い結果の誤保存を防ぐ
            stale = replace(s, print_mm=self.result[1].print_mm) != self.result[1]
            for b in (self.export_button, self.copy_button): b.setEnabled(not stale and s.text != "")
            self.idle_bar("設定が変わりました。「生成」を押してください" if stale else "完了")
            if not stale: self.bar.setValue(1); s = self.result[1]
        if self.result and s == self.result[1]:  # 生成時の設定なら確定版
            self.preview.request(s, self.result[0]["qr"].get_version(), "生成で確定")
        else:
            self.preview.request(s)

    def idle_bar(self, text):
        self.bar.setRange(0, 1); self.bar.setValue(0); self.bar.setFormat(text)

    def settings(self):
        get = lambda w: w.currentData() if isinstance(w, QComboBox) else w.isChecked() if isinstance(w, QCheckBox) else w.text() if isinstance(w, (QLineEdit, TextBox)) else w.value()
        return engine.Settings(**{k: get(w) for k, w in self.w.items()})

    def apply(self, s):
        for k, v in asdict(s).items():
            w = self.w[k]
            if isinstance(w, FontBox): w.setText(v)
            elif isinstance(w, QComboBox): w.setCurrentIndex(CHOICES[k].index(v))
            elif isinstance(w, QCheckBox): w.setChecked(v)
            elif isinstance(w, (QLineEdit, TextBox)): w.setText(v)
            else: w.setValue(v)

    def open_image(self):
        p = QFileDialog.getOpenFileName(self, "画像", "", "画像 (" + " ".join(f"*.{x}" for x in engine.EXTENSIONS) + ");;すべて (*)")[0]
        if p:
            self.set_image(p)

    def generate(self):
        self.used, self.started = self.settings(), time.monotonic()
        self.lock(True)
        self.bar.setRange(0, 0); self.bar.setFormat("準備中…"); self.result = None; self.view.clear()
        self.copy_button.setEnabled(False)
        self.worker = Worker(self.used)
        self.worker.progress.connect(self.on_progress)
        self.worker.done.connect(self.show_result)
        self.worker.failed.connect(self.on_failed)
        self.worker.stopped.connect(lambda: (self.info.setText("キャンセルしました"), self.idle_bar("キャンセルしました")))
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def lock(self, busy):
        for w in [*self.w.values(), *self.buttons]: w.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)
        for b in (self.export_button, self.copy_button): b.setEnabled(not busy and self.result is not None)
        self.w["version"].setEnabled(not busy and not self.w["auto"].isChecked())

    def cancel(self):
        self.worker.requestInterruption(); self.info.setText("キャンセル中(現在の候補の完了待ち)")

    def on_progress(self, done, total, message):
        self.bar.setRange(0, total); self.bar.setValue(done); self.bar.setFormat("生成中 %p%  (%v/%m)")
        for a, b in (("粗探索", "サイズを比較中"), ("詳細探索", "仕上げ中"), ("v", "Version "), ("mask", "マスク")): message = message.replace(a, b)
        self.info.setText(f"{message}\n経過 {time.monotonic() - self.started:.1f}秒")

    def on_failed(self, message):
        self.idle_bar("失敗しました"); self.info.setText(message); QMessageBox.warning(self, "エラー", message)

    def on_finished(self):
        self.lock(False)

    def show_result(self, r):
        self.result = (r, self.used)
        self.bar.setRange(0, 1); self.bar.setValue(1); self.bar.setFormat("完了")
        self.info.setText(self.summary(r))
        sc = r["score"]
        detail = r["info"] + (f"\n重み付き {sc['weighted']:.1%} エッジ {sc['edge']:.1%} 輪郭 {sc['contour']:.1%} 遮蔽 {sc['occlusion']:.1%}" if sc else "")
        self.info.setToolTip("\n".join([detail] + [f"{d.name}: {d.error}" for d in r["diagnosis"] if d.error]))
        self.update_preview(); self.tabs.setCurrentIndex(0); self.redraw()

    def summary(self, r):
        v, n = r["qr"].get_version(), r["qr"].get_size()
        lines = [f"Version {v}({n}×{n}マス) / 誤り訂正 {self.used.ecl} / 作成時間 {time.monotonic() - self.started:.1f}秒",
                 "読み取り確認: " + " / ".join(f"{d.name} {d.status}" for d in r["diagnosis"] if d.available or d.error)]
        if r["score"]: lines.append(f"画像との一致度: {r['score']['pixel']:.0%}(縮小・ぼかし後の読み取り成功 {r['robust']:.0%})")
        if any(d.name == "OpenCV" and not d.match for d in r["diagnosis"]):
            lines.append("一部の読み取りソフトで失敗しました。使うスマートフォンで読めるか確認してください。")
        if self.used.mode != "standard": lines.append("※ アートモードでは規格外の埋め草を使います。")
        width, s = r["image"].width, self.used
        if r["ssim"] is not None: lines.append(f"SSIM: {r['ssim']:.3f}")
        lines[2:2] = [f"注意: {w}" for w in r["warnings"]]
        if s.print_mm: lines.append(f"印刷時の1マス: {s.print_mm / (n + 2 * s.border):.2f}mm")
        lines += ["", "【QRコードの仕様】", *spec.describe(r["qr"], r["text"], s.ecl, s.mode),
                  f"画像: {width}×{width}px(1マス{s.scale}px、余白{s.border}マス)"]
        return "\n".join(lines)

    def redraw(self):
        if not self.result: return
        r, s = self.result
        art, normal = r["image"], r["normal"]
        kind = self.kind.currentIndex()
        src = r["source"] or Image.new("RGB", art.size, "white")
        if kind == 3:
            im = Image.new("RGB", (art.width * 3 + 16, art.height), "gray")
            for i, part in enumerate((ImageOps.pad(src, art.size, color="gray"), normal, art)): im.paste(part, (i * (art.width + 8), 0))
        else: im = [art, normal, src][kind]
        im = im.convert("RGB")
        q = QImage(im.tobytes(), im.width, im.height, im.width * 3, QImage.Format_RGB888).copy()
        pix = QPixmap.fromImage(q)
        z = self.zoom.currentText()
        size = self.area.viewport().size() if z == "全体" else pix.size() * (int(z[:-1]) / 100)
        limit = (24_000_000 / (pix.width() * pix.height())) ** .5  # 表示用メモリの上限
        fit = min(size.width() / pix.width(), size.height() / pix.height(), max(limit, 1))
        # 拡大は整数倍、縮小は平滑化(モアレ対策)
        if fit >= 1: pix = pix.scaled(pix.size() * int(fit), Qt.KeepAspectRatio, Qt.FastTransformation)
        else: pix = pix.scaled(pix.size() * fit, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.view.setPixmap(pix)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if getattr(self, "result", None): self.redraw()

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning(): self.worker.requestInterruption(); self.worker.wait()
        self.preview.shutdown(); self.hold.stop()
        for key, value in (("geometry", self.saveGeometry()), ("split", self.split.saveState()), ("advanced", self.advanced.isChecked())):
            self.store.setValue(key, value)
        event.accept()

    def export(self):
        if not self.result: return
        p, chosen = QFileDialog.getSaveFileName(self, "保存", "qr", "PNG (*.png);;SVG (*.svg);;PDF (*.pdf);;JPEG (*.jpg);;WebP (*.webp);;TIFF (*.tif);;BMP (*.bmp)")
        if not p: return
        if not Path(p).suffix: p += chosen[chosen.index("*") + 1:-1]
        r, s = self.result
        try: engine.save_image(r, replace(s, print_mm=self.w["print_mm"].value()), p)
        except (OSError, ValueError) as e: QMessageBox.warning(self, "エラー", str(e))

    def save(self):
        p = QFileDialog.getSaveFileName(self, "保存", "project.json", "JSON (*.json)")[0]
        if not p: return
        try: engine.save_project(self.settings(), p)
        except (OSError, ValueError) as e: QMessageBox.warning(self, "エラー", str(e))

    def load(self):
        p = QFileDialog.getOpenFileName(self, "読込", "", "JSON (*.json)")[0]
        if not p: return
        try: self.apply(engine.load_project(p))
        except (OSError, ValueError, TypeError) as e: QMessageBox.warning(self, "エラー", str(e))

if __name__ == "__main__":
    app = QApplication(sys.argv); w = Window(); w.show(); sys.exit(app.exec())
