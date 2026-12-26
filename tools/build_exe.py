"""実行ファイルを作って圧縮する(動かしたOS向け): python tools/build_exe.py"""
import platform, shutil, subprocess, sys
from importlib.metadata import distribution
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / "dist" / "Piqode"
subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "piqode.spec"], cwd=root, check=True)
for name in ("LICENSE.md", "README.md"): shutil.copy(root / name, out)
# 同梱ライブラリのライセンス表記
for name in ("PySide6-Essentials", "shiboken6", "numpy", "pillow", "pi-heif", "zxing-cpp", "opencv-python-headless", "qrcodegen", "pyinstaller"):
    d = distribution(name)
    folder = out / "licenses" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "METADATA.txt").write_text(d.read_text("METADATA") or "", encoding="utf-8")
    for f in d.files or []:
        if any(k in f.name.upper() for k in ("LICENSE", "COPYING", "NOTICE")) and Path(d.locate_file(f)).is_file():
            shutil.copy(d.locate_file(f), folder / f.name)
# UNIX系は実行権限とリンクが残るtar.gzにする
name, kind = {"win32": ("windows", "zip"), "darwin": (f"macos-{platform.machine()}", "gztar")}.get(sys.platform, ("linux", "gztar"))
print(shutil.make_archive(str(root / "dist" / f"Piqode-{name}"), kind, out.parent, out.name))
