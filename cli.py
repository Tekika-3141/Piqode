"""コマンドライン版。例: python cli.py "https://example.com" -i photo.jpg -o qr.png"""
import argparse, sys
from dataclasses import asdict, replace
from qr_art import engine, spec

def own_console():
    """exeをダブルクリックした(終了すると画面が閉じる)かどうか"""
    if sys.platform != "win32" or not getattr(sys, "frozen", False): return False
    import ctypes
    return ctypes.windll.kernel32.GetConsoleProcessList((ctypes.c_uint * 2)(), 2) == 1

def usage():
    print("Piqodeのコマンドライン版です。ターミナルから実行してください。")
    print(r'例: .\piqode-cli.exe "https://example.com" --mode standard -o qr.png' if sys.platform == "win32"
          else './piqode-cli "https://example.com" --mode standard -o qr.png')
    print("画面で操作する場合は Piqode を起動してください。\n")
    try: parse(["--help"])
    except SystemExit: pass
    if own_console(): input("\nEnterキーで閉じます...")

def parse(argv=None):
    p = argparse.ArgumentParser(prog="cli.py", description="画像に近いQRコードを作成します")
    p.add_argument("text", nargs="?", help="文章・URL(- は標準入力)")
    p.add_argument("-o", "--output", required=True, help="png jpg bmp webp tif pdf svg")
    p.add_argument("-i", "--image", help="画像ファイル")
    p.add_argument("-p", "--project", help="設定JSON(他の指定が優先)")
    p.add_argument("-q", "--quiet", action="store_true", help="進捗と仕様を表示しない")
    for k, d in asdict(engine.Settings()).items():
        if k in ("text", "image"): continue
        flag = "--" + k.replace("_", "-")
        if k == "mask": p.add_argument(flag, type=int, choices=range(8), help="省略時は自動")
        elif k in engine.CHOICES: p.add_argument(flag, choices=engine.CHOICES[k], help=f"既定 {d}")
        elif isinstance(d, bool): p.add_argument(flag, action=argparse.BooleanOptionalAction, default=None, help=f"既定 {d}")
        else: p.add_argument(flag, type=type(d), help=f"既定 {d}".replace("%", "%%"))
    return p.parse_args(argv)

def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"): stream.reconfigure(errors="replace")
    if not (sys.argv[1:] if argv is None else argv):
        usage()
        return 2
    a = parse(argv)
    try:
        s = engine.load_project(a.project) if a.project else engine.Settings()
        given = {k: v for k, v in vars(a).items() if k in asdict(s) and v is not None}
        if given.get("text") == "-": given["text"] = sys.stdin.buffer.read().decode("utf-8-sig").rstrip("\r\n")
        if a.version is not None and a.auto is None: given["auto"] = False  # 版指定なら手動
        s = replace(s, **given)
        report = (lambda *_: None) if a.quiet else lambda d, t, m: print(f"[{d}/{t}] {m}", file=sys.stderr)
        r = engine.generate(s, report)
        path = engine.save_image(r, s, a.output)
    except KeyboardInterrupt: return 130
    except (OSError, ValueError, TypeError) as e:
        print(f"エラー: {e}", file=sys.stderr); return 1
    for w in r["warnings"]: print(f"警告: {w}", file=sys.stderr)
    if not a.quiet:
        print(*spec.describe(r["qr"], r["text"], s.ecl, s.mode), sep="\n")
        if r["ssim"] is not None: print(f"SSIM: {r['ssim']:.3f}")
        print("読み取り確認: " + " / ".join(f"{k} {'成功' if v else '失敗'}" for k, v in r["checks"].items()))
    print(f"保存しました: {path}")
    return 0

if __name__ == "__main__": sys.exit(main())
