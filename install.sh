#!/bin/sh
# Linux / macOS 用のインストール。Windowsの .venv と混ざらないように .venv-unix を使う
cd "$(dirname "$0")" || exit 1
VENV=.venv-unix
PY="$VENV/bin/python"
ok() { "$1" -c 'import sys; sys.exit(sys.version_info < (3, 12))' >/dev/null 2>&1; }
fail() { echo "$1" >&2; exit 1; }

if ! "$PY" -m pip --version >/dev/null 2>&1; then
    BASE=""
    for c in "$PYTHON" python3.14 python3.13 python3.12 python3 python; do
        if [ -n "$c" ] && ok "$c"; then BASE="$c"; break; fi
    done
    [ -n "$BASE" ] || fail "Python 3.12 以降が見つかりません。インストールしてから、もう一度実行してください。"
    echo "[1/2] 専用の実行環境を作成しています ($BASE)..."
    rm -rf "$VENV"   # 作りかけや壊れた環境は作り直す
    "$BASE" -m venv "$VENV" || { rm -rf "$VENV"; fail "実行環境を作れません。Debian/Ubuntuでは 'sudo apt install python3-venv' が必要です。"; }
fi
echo "[2/2] ライブラリをインストールしています(初回は数分かかります)..."
"$PY" -m pip install --disable-pip-version-check -r requirements.txt \
    || fail "インストールに失敗しました。上のメッセージとインターネット接続を確認してください。"
echo "インストールが完了しました。./run.sh で起動できます。"
