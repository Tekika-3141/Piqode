"""OpenCV QRCodeDetector: ECI付きQRが終端子の後ろまで解析される不具合の最小再現。
必要なもの: opencv-python(-headless) と numpy のみ。   python repro.py
行列は生成済み(生成側は make_matrices.py)。zxing-cpp / pyzbar があれば比較も表示する。"""
import os
import sys
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
import cv2
import numpy as np

TEXT = "QR 123 \u30c6\u30b9\u30c8"  # ECI 26 (UTF-8)。全ケース同一、誤り訂正レベルL
MATRICES = {
    "standard_v3_eci": (29, "1fc4447f 105c1a41 17506b5d 1749995d 175d0b5d 10553e41 1fd5557f 16b000 1a635876 f8bbbbe 1f73e52b 1abf94c8 16466602 101af412 45ac128 10e2202 1c6983d3 59df2d5 167b7761 19d4f2b 16442ff1 126713 1fd41b5c 10486b1f 174511f4 175728a5 17493d69 105dde95 1fdaf6da"),  # mask 7
    "standard_v10_eci": (57, "1fd9ff2ea315e7f 105e15c449ff241 1755409d4cf865d 1755fa27f64025d 174bff27e31725d 105e15c449ff441 1fd55555555557f 640944036d00 19ce27ffc57392f 126cc12afd92eb 1ec915c7be887b7 1812bf6da214939 75eeb3cf640240 cbd44925ceace9 187f15c70dbb8bc 1d24bf6da214ed6 9dfeb3cf640987 d9944925cea229 2c6d5c70dbb73c 6807f6fa214d36 165a2b3ff643bf7 6bcc49d5cea1d7 f595c80db8400 158fbf63aed82f8 1a6b4917fa8c7bf b8577ad5026d11 11f86a37c533df4 1f11809c4cfaf12 155fc5dd49bf15b 1d193f2c6315517 df02a37f600bf3 6af80940cfa109 1fdac5dc89bf72c ea87f2b2315d97 5612a327600fd3 193c40948cf9209 a7245dc89bc4cc 14bf3f2b2317d7a 1c786a327600e2c 1238009c8036f85 54d27f28573be6 6084c142fd9287 13da95c57e8849f 10bbbf6ba2143fd 10dcab32b6407e0 bbac4941ceaa49 14d595c54dbb01c 1f0b7f6ba214db6 5f2b37f640bf7 1b04945cea119 1fc195c54dbb75c 105bff6c6215f16 17516b37f640bf7 1746849e5ceb1e5 174815cf0db9590 1051ff65aed833b 1fddc910fa8c65d"),  # mask 4
    "standard_v3_noeci": (29, "1fc9997f 1053e541 175f945d 174eee5d 1750d65d 105ac141 1fd5557f 194f00 1a642f76 a66679 1cc1a44 7a06b0e 1ac11199 71f29b2 6d13e45 14a5dd6b 47ef440 9042fbc 1244884b 792b001 14d759f5 1bbb18 1fdbe75e 10479512 174667f1 1752f5a1 174ac36d 105222de 1fd1831e"),  # mask 7
    "mixed_v3_noeci": (29, "1fc9997f 10477741 175ddd5d 174eee5d 1744445d 10488841 1fd5557f 1ddd00 1df666c4 12366630 6f888a9 7a222f3 1611140 1a0bbb63 3f37714 e25ddb2 1b566666 2966668 15d88806 f0e229f 11fd11fc 17bb16 1fd77552 1059dd19 175e67f9 174e67fe 17548a75 105222ab 1fd51149"),  # mask 0
    "art_v3_eci": (29, "1fc0007f 10538041 174a005d 1750005d 1740e05d 1057fc41 1fd5557f f1f00 1f7c03aa 6304186 af400a5 caf40d4 8e540c5 9868063 5c340cb 58a403a 4e0805d 1cac80c9 14e780a6 1231415a 167843f2 1e0d1b 1fdffd52 1047fd13 1751f1f3 175400d4 1754418a 105080ad 1fd00154"),  # mask 2
}
CASES = [  # (行列名, 説明, 影響を受ける版での結果)。正しい結果はすべてOK
    ("standard_v3_eci", "Standard V3 ECI   : 終端後の整列0bit、続けて埋め草0xEC", "FAIL"),
    ("standard_v10_eci", "Standard V10 ECI  : 終端後の整列6bit(偶然停止する)", "OK"),
    ("standard_v3_noeci", "V3 noECI byte     : ECIなし対照。整列0bitは同じ(アプリはECIを省略しない)", "OK"),
    ("art_v3_eci", "Art V3 ECI        : 埋め草が画像依存(規格の236/17ではない)", "FAIL"),
    ("mixed_v3_noeci", "V3 noECI mixed    : 別件。先頭が英数字だと後続のUTF-8を拒否する", "FAIL"),
]

def image(name, scale=8, border=4):
    n, rows = MATRICES[name]
    m = np.array([[int(c) for c in format(int(r, 16), "b").zfill(n)] for r in rows.split()], np.uint8)
    return ((1 - np.pad(m, border)) * 255).astype(np.uint8).repeat(scale, 0).repeat(scale, 1)

def decode(img):
    detector = cv2.QRCodeDetector()
    found, points = detector.detect(img)
    if not found:
        return False, "", ""
    try:
        return True, detector.decode(img, points)[0], ""
    except cv2.error as e:
        return True, "", getattr(e, "err", str(e))

def others(img):
    out = []
    try:
        import zxingcpp
        out.append("ZXing=" + ("OK" if any(r.text == TEXT for r in zxingcpp.read_barcodes(img)) else "FAIL"))
    except ImportError:
        pass
    try:
        from pyzbar import pyzbar
        out.append("ZBar=" + ("OK" if any(r.data == TEXT.encode() for r in pyzbar.decode(img)) else "FAIL"))
    except (ImportError, OSError):
        pass
    return " ".join(out)

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(errors="replace")
    print("OpenCV", cv2.__version__)
    bug = False
    for name, label, affected in CASES:
        img = image(name)
        detected, text, error = decode(img)
        actual = "OK" if text == TEXT else "FAIL"
        bug |= name == "standard_v3_eci" and actual == "FAIL"
        print(f"{label}\n  correct=OK actual={actual} (detected={detected}{', error=' + error if error else ''}) {others(img)}")
    print("RESULT:", "BUG REPRODUCED" if bug else "not reproduced")
    raise SystemExit(1 if bug else 0)
