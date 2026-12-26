"""OpenCVの不具合による既知の失敗は「失敗するはず」として扱う。
strictなので、OpenCVの更新などで成功するようになるとテストが落ちて気づける。"""
import re
from pathlib import Path
import pytest

KNOWN = set(re.findall(r"test_decode_matrix\w*\[[^\]]+\]",
    (Path(__file__).parents[1] / "docs/results/known_failures.txt").read_text(encoding="utf-8")))

def pytest_collection_modifyitems(items):
    for item in items:
        if item.name in KNOWN:
            item.add_marker(pytest.mark.xfail(reason="OpenCVの不具合(docs/DECODER.md)", strict=True))
