"""QRコアと埋め草最適化。qrcodegen 1.8.0 の非公開APIに依存。"""
from functools import lru_cache
import numpy as np
from qrcodegen import QrCode, QrSegment

ECL = dict(L=QrCode.Ecc.LOW, M=QrCode.Ecc.MEDIUM, Q=QrCode.Ecc.QUARTILE, H=QrCode.Ecc.HIGH)
MASKS = [lambda x,y:(x+y)%2, lambda x,y:y%2, lambda x,y:x%3, lambda x,y:(x+y)%3,
         lambda x,y:(x//3+y//2)%2, lambda x,y:x*y%2+x*y%3,
         lambda x,y:(x*y%2+x*y%3)%2, lambda x,y:((x+y)%2+x*y%3)%2]

ALNUM = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:")
MODES = (QrSegment.Mode.NUMERIC, QrSegment.Mode.ALPHANUMERIC, QrSegment.Mode.BYTE)

class Kanji(str):
    """漢字モードを使う文章の目印"""

def kanji_value(c):
    """漢字モードの13bit値。対象外の文字はNone"""
    try: b = c.encode("shift_jis")
    except UnicodeEncodeError: return None
    n = int.from_bytes(b, "big")
    base = 0x8140 if 0x8140 <= n <= 0x9FFC else 0xC140 if 0xE040 <= n <= 0xEBBF else None
    if len(b) != 2 or base is None: return None
    return ((n - base) >> 8) * 0xC0 + ((n - base) & 0xFF)

def prepare(text, kanji):
    """ASCII以外がすべて漢字モードの対象ならKanji、それ以外はそのまま(UTF-8)"""
    ok = kanji and not text.isascii() and all(c.isascii() or kanji_value(c) is not None for c in text)
    return Kanji(text) if ok else text

def make_kanji(text):
    return QrSegment(QrSegment.Mode.KANJI, len(text), [v >> i & 1 for v in map(kanji_value, text) for i in range(12, -1, -1)])

def segments(text, ver):
    """総ビット数が最小になるモード分割(動的計画法、単位は1/6ビット)"""
    kanji = isinstance(text, Kanji)
    modes = MODES + ((QrSegment.Mode.KANJI,) if kanji else ())
    count = len(modes)
    heads = [(4 + m.num_char_count_bits(ver)) * 6 for m in modes]
    cost, paths = [0] * count, [[] for _ in modes]
    for i, c in enumerate(text):
        step = [20 if c in "0123456789" else None, 33 if c in ALNUM else None, len(c.encode()) * 48 if c.isascii() or not kanji else None]
        if kanji: step.append(78 if not c.isascii() else None)
        new, newp = [10**12] * count, [None] * count
        for m in range(count):
            if step[m] is None: continue
            options = [(heads[m], [])] if i == 0 else [(cost[p] if p == m else (cost[p] + 5) // 6 * 6 + heads[m], paths[p]) for p in range(count) if paths[p] is not None]
            base, path = min(options, key=lambda o: o[0])
            new[m], newp[m] = base + step[m], path + [m]
        cost, paths = new, newp
    best = min((m for m in range(count) if paths[m] is not None), key=lambda m: (cost[m] + 5) // 6) if text else 2
    out, start, path = [], 0, paths[best]
    for i in range(1, len(text) + 1):
        if i == len(text) or path[i] != path[start]:
            part = text[start:i]
            out.append([QrSegment.make_numeric, QrSegment.make_alphanumeric, lambda t: QrSegment.make_bytes(t.encode()), make_kanji][path[start]](part))
            start = i
    return out if kanji or text.isascii() else [QrSegment.make_eci(26)] + out

def used_bits(text, ver):
    total = 0
    for s in segments(text, ver):
        n = s.get_mode().num_char_count_bits(ver)
        if s.get_num_chars() >> n: return 10**9
        total += 4 + n + len(s.get_data())
    return total

def min_version(text, ecl):
    for v in range(1, 41):
        if used_bits(text, v) <= QrCode._get_num_data_codewords(v, ecl) * 8: return v
    raise ValueError("どのバージョンにも入りきりません")

def header(text, ver, ecl):
    bits = []
    put = lambda v, n: bits.extend(v >> i & 1 for i in range(n-1, -1, -1))
    for s in segments(text, ver):
        m = s.get_mode()
        n = m.num_char_count_bits(ver)
        if s.get_num_chars() >> n: raise ValueError("文字数が上限を超えています")
        put(m.get_mode_bits(), 4); put(s.get_num_chars(), n); bits.extend(s.get_data())
    cap = QrCode._get_num_data_codewords(ver, ecl) * 8
    if len(bits) > cap: raise ValueError("このバージョン/誤り訂正レベルには入りきりません")
    bits += [0] * min(4, cap - len(bits))
    bits += [0] * (-len(bits) % 8)
    return bytes(int("".join(map(str, bits[i:i+8])), 2) for i in range(0, len(bits), 8))

def standard(text, ver, ecl, mask=None):
    return QrCode.encode_segments(segments(text, ver), ecl, ver, ver, -1 if mask is None else mask, False)

def positions(qr):
    """コードワードのビット順に対応する (x, y)"""
    q = QrCode.__new__(QrCode)  # 機能パターンの位置だけを再現(非公開API)
    q._version, q._errcorlvl, q._size = qr.get_version(), qr.get_error_correction_level(), qr.get_size()
    q._modules = [[False] * q._size for _ in range(q._size)]
    q._isfunction = [[False] * q._size for _ in range(q._size)]
    q._draw_function_patterns()
    size, out = qr.get_size(), []
    for right in range(size - 1, 0, -2):
        if right <= 6: right -= 1
        for vert in range(size):
            for j in range(2):
                x = right - j
                y = size - 1 - vert if (right + 1) & 2 == 0 else vert
                if not q._isfunction[y][x]: out.append((x, y))
    return out

def layout(ver, ecl):
    """ブロックごとのデータ長、ECC長、インターリーブ順(ブロック, 位置)"""
    ndata = QrCode._get_num_data_codewords(ver, ecl)
    raw = QrCode._get_num_raw_data_modules(ver) // 8
    nblocks = QrCode._NUM_ERROR_CORRECTION_BLOCKS[ecl.ordinal][ver]
    necc = QrCode._ECC_CODEWORDS_PER_BLOCK[ecl.ordinal][ver]
    short = raw // nblocks - necc
    lens = [short + (i >= nblocks - raw % nblocks) for i in range(nblocks)]
    order = [(b, i) for i in range(max(lens)) for b in range(nblocks) if i < lens[b]]
    order += [(b, lens[b] + i) for i in range(necc) for b in range(nblocks)]
    return lens, necc, order

@lru_cache(maxsize=None)
def rs_table(necc):
    """生成多項式の256倍分を整数にまとめた表"""
    div = QrCode._reed_solomon_compute_divisor(necc)
    return tuple(int.from_bytes(bytes(QrCode._reed_solomon_multiply(d, f) for d in div), "big") for f in range(256))

def remainder(data, necc):
    """qrcodegenの剰余計算と同じ結果を表引きで求める"""
    table, top, keep, r = rs_table(necc), 8 * (necc - 1), (1 << 8 * necc) - 1, 0
    for b in data: r = ((r << 8) & keep) ^ table[b ^ (r >> top)]
    return r.to_bytes(necc, "big")

@lru_cache(maxsize=None)
def unit_ecc(k, necc, byte, bit):
    """1ビットだけ立てたブロックのECC。マスクや版をまたいで再利用する"""
    unit = bytearray(k); unit[byte] = 1 << bit
    return remainder(unit, necc)

def build(prefix, ver, ecl, mask, dark, weight, tick=lambda: None):
    lens, necc, order = layout(ver, ecl)
    ndata = sum(lens)
    pos = positions(QrCode(ver, ecl, bytes(ndata), mask))
    where = {cw: pos[n*8:n*8+8] for n, cw in enumerate(order)}
    dark, weight, masked = dark.tolist(), weight.tolist(), MASKS[mask]  # NumPyの要素参照は遅い
    data = bytearray(prefix.ljust(ndata, b"\0"))
    start = 0
    for b, k in enumerate(lens):
        tick()  # キャンセル確認
        block = data[start:start+k]
        free = [i for i in range(k) if start + i >= len(prefix)]
        nvar = len(free) * 8
        rows = [0] * ((k + necc) * 8)   # 各ビットがどの自由変数に依存するか
        for v in range(nvar):
            byte, bit = free[v//8], 7 - v % 8
            rows[byte*8 + v % 8] = 1 << v
            for e, val in enumerate(unit_ecc(k, necc, byte, bit)):
                for t in range(8):
                    if val >> (7-t) & 1: rows[(k+e)*8 + t] |= 1 << v
        base = bytes(block) + remainder(block, necc)
        cand = []
        for i in range(k + necc):
            for t, (x, y) in enumerate(where[b, i]):
                want = int(dark[y][x]) ^ (masked(x, y) == 0)
                cand.append((weight[y][x], rows[i*8+t], want ^ (base[i] >> (7-t) & 1)))
        basis = {}
        for _, row, rhs in sorted(cand, key=lambda c: -c[0]):
            if len(basis) == nvar: break  # 全変数が決まれば残りは結果を変えない
            while row:
                p = row.bit_length() - 1
                if p not in basis: basis[p] = (row, rhs); break
                row ^= basis[p][0]; rhs ^= basis[p][1]
        u = 0
        for p in sorted(basis):
            row, rhs = basis[p]
            u |= (rhs ^ (row & u).bit_count() & 1) << p
        for v in range(nvar):
            if u >> v & 1: data[start + free[v//8]] |= 1 << (7 - v % 8)
        start += k
    return QrCode(ver, ecl, bytes(data), mask)


def matrix(qr):
    n = qr.get_size()
    return np.array([[qr.get_module(x, y) for x in range(n)] for y in range(n)])
