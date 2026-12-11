#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ "$(uname -s)" != Darwin ]; then
  echo '这个启动器仅适用于 macOS。'
  exit 1
fi
PYTHON="${PYMENU_PYTHON:-/Library/Frameworks/Python.framework/Versions/3.14/bin/python3}"
if [ ! -x "$PYTHON" ]; then
  echo '请安装 python.org macOS Python 3.14（包含 Tk），或通过 PYMENU_PYTHON 指定解释器。'
  read -r -p '按回车退出…' _reply
  exit 1
fi
"$PYTHON" -c 'import sys, tkinter; assert sys.version_info >= (3, 14), "需要 Python 3.14 或以上"'
exec "$PYTHON" src/launch.py
