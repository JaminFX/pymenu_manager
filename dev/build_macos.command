#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYMENU_BUILD_PYTHON:-/Library/Frameworks/Python.framework/Versions/3.14/bin/python3}"
if [ ! -x "$PYTHON" ]; then
  echo '请先安装 python.org 的 macOS universal2 Python 3.14，或设置 PYMENU_BUILD_PYTHON。'
  exit 1
fi
exec "$PYTHON" dev/tools/build_macos.py --arch universal2 "$@"
