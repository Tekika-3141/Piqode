"""QRの生成側。repro.py に埋め込む行列を作る(プロジェクトのコードを使用)。
python tools/opencv_repro/make_matrices.py > matrices.txt"""
import sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from qr_art import core, engine
import decoder_report as R

TEXT = "QR 123 テスト"
E = core.ECL["L"]

def no_eci(ver, mixed=False):  # 診断比較専用。製品はECIを省略しない
    segs = core.segments(TEXT, ver)[1:] if mixed else [core.QrSegment.make_bytes(TEXT.encode())]
    return core.QrCode.encode_segments(segs, E, ver, ver, -1, False)

with tempfile.TemporaryDirectory() as tmp:
    s = engine.Settings(text=TEXT, image=R.picture(Path(tmp) / "a.png"))
    art = core.build(core.header(TEXT, 3, E), 3, E, 2, *engine.target(s, 29))
for name, qr in [("standard_v3_eci", core.standard(TEXT, 3, E)), ("standard_v10_eci", core.standard(TEXT, 10, E)),
                 ("standard_v3_noeci", no_eci(3)), ("mixed_v3_noeci", no_eci(3, True)),
                 ("art_v3_eci", art)]:
    m, n = core.matrix(qr), qr.get_size()
    rows = " ".join(f"{int(''.join('1' if b else '0' for b in row), 2):x}" for row in m)
    print(f'    "{name}": ({n}, "{rows}"),  # mask {qr.get_mask()}')
