"""診断用デコーダー(合否は engine.validate() が決める)。"""
import logging, time
from dataclasses import dataclass, asdict
import numpy as np, cv2, zxingcpp
from . import core

log = logging.getLogger("qr_art.decoders")

@dataclass
class DecodeResult:
    name: str
    available: bool = True
    detected: bool = False
    decoded: bool = False      # 何らかの文字列を取り出せた
    match: bool = False        # 入力と完全一致
    text: str = ""
    corners: list | None = None
    error: str = ""            # 内部例外の内容
    ms: float = 0.0

    @property
    def status(self):
        if not self.available: return "利用不可" if self.error else "未導入"
        if self.match: return "成功"
        if self.error: return "検出成功・内部例外" if self.detected else "内部例外"
        if self.decoded: return "復号内容が不一致"
        return "検出成功・復号失敗" if self.detected else "検出失敗"

class Decoder:
    name = ""
    def read(self, img, text):
        r, start = DecodeResult(self.name), time.perf_counter()
        try: self._read(img, r)
        except Exception as e: r.error = f"{type(e).__name__}: {e}".strip()
        r.ms = (time.perf_counter() - start) * 1000
        r.decoded = bool(r.text)
        r.match = r.text == text
        return r

class ZXingDecoder(Decoder):
    name = "ZXing"
    def _read(self, img, r):
        found = zxingcpp.read_barcodes(img)  # 検出と復号は分離できないAPI
        if found:
            p = found[0].position
            r.detected, r.text = True, found[0].text
            r.corners = [[q.x, q.y] for q in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)]

class OpenCVDecoder(Decoder):
    """detect()とdecode()を別々に呼ぶ(validate()と同判定なのはテストで確認)。"""
    name = "OpenCV"
    def _read(self, img, r):
        a, d = np.array(img.convert("L")), cv2.QRCodeDetector()
        ok, points = d.detect(a)
        if ok:
            r.detected, r.corners = True, points.reshape(4, 2).tolist()
            r.text = d.decode(a, points)[0]

class ZBarDecoder(Decoder):
    """任意依存(pyzbar)。未導入なら available=False。"""
    name = "ZBar"
    def read(self, img, text):
        try: from pyzbar import pyzbar
        except ModuleNotFoundError as e:
            if e.name == "pyzbar": return DecodeResult(self.name, available=False)
            return DecodeResult(self.name, available=False, error=f"{type(e).__name__}: {e}")
        except (ImportError, OSError) as e:  # 共有ライブラリ(libzbar / DLL)が読めない
            return DecodeResult(self.name, available=False, error=f"{type(e).__name__}: {e}")
        self.lib = pyzbar
        return super().read(img, text)

    def _read(self, img, r):
        found = self.lib.decode(img.convert("L"), symbols=[self.lib.ZBarSymbol.QRCODE])
        if found:
            r.detected, r.text = True, found[0].data.decode("utf-8", "replace")
            r.corners = [[p.x, p.y] for p in found[0].polygon]

DECODERS = (ZXingDecoder(), OpenCVDecoder(), ZBarDecoder())

def diagnose(img, text, decoders=DECODERS):
    results = [d.read(img, text) for d in decoders]
    for r in results: log.debug("%s", asdict(r))
    return results

def opencv_eci_bug_expected(text, ver, ecl):
    """standardモードの非ASCIIで、OpenCV内蔵デコーダーのECI不具合が起きる条件か。
    decodeECI() が再帰で終端子まで読んだ後も外側のループが次の4bitを読むため、
    終端子後の整列ゼロが4bit未満かつ埋め草があると失敗する。"""
    if text.isascii(): return False
    used = core.used_bits(text, ver)
    cap = core.QrCode._get_num_data_codewords(ver, core.ECL[ecl]) * 8
    end = used + min(4, cap - used)
    align = -end % 8
    return align < 4 and end + align < cap
