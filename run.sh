#!/bin/sh
cd "$(dirname "$0")" || exit 1
PY=.venv-unix/bin/python
if ! "$PY" -c 'import gui' >/dev/null 2>&1; then
    echo "必要なものが不足しているため、インストールします..."
    sh ./install.sh || exit 1
fi
"$PY" gui.py
status=$?
if [ "$status" -ne 0 ]; then
    echo "起動できないか、異常終了しました。上のメッセージを確認してください。" >&2
    echo "Linuxで 'xcb' のエラーが出る場合: sudo apt install libxcb-cursor0 libgl1 libegl1" >&2
fi
exit "$status"
