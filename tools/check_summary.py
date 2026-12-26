"""pytestの結果を、Linuxで確認済みの既知の失敗28件と比べる。 python tools/check_summary.py check_results"""
import sys, xml.etree.ElementTree as ET
from pathlib import Path

def main(folder):
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(errors="replace")
    xml = Path(folder) / "pytest.xml"
    if not xml.exists():
        print("pytest.xml がありません(テストが実行できていません)"); return 1
    known = set((Path(__file__).resolve().parents[1] / "docs/results/known_failures.txt").read_text(encoding="utf-8").split("\n")) - {""}
    total, failed, skipped, ran = 0, set(), 0, set()
    for c in ET.parse(xml).getroot().iter("testcase"):
        total += 1
        name = f"{c.get('classname')}::{c.get('name')}"
        ran.add(name)
        if c.find("failure") is not None or c.find("error") is not None: failed.add(name)
        elif c.find("skipped") is not None: skipped += 1
    print(f"総数 {total} / 失敗 {len(failed)} / スキップ {skipped}")
    for title, names in (("Linuxにない失敗(要確認)", failed - known), ("Linuxでは失敗するが成功した項目", (known & ran) - failed),
                         ("実行されなかった既知の項目(要確認)", known - ran)):
        print(f"{title}: {len(names)}件")
        for n in sorted(names): print("  " + n)
    return 1 if failed - known or known - ran else 0

if __name__ == "__main__": raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "check_results"))
