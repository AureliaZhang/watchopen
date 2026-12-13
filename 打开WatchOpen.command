#!/bin/bash
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
WATCHOPEN_ROOT="$(cd "$(dirname "$0")" && pwd)"
if [ "$(uname -s)" != Darwin ]; then
  echo '请在 Mac 上打开 WatchOpen.app；这里是 Docker，无法连接你的手机。' >&2
  exit 1
fi
if [ ! -x "$WATCHOPEN_ROOT/.runtime/macos-venv/bin/python" ]; then
  bash "$WATCHOPEN_ROOT/01-准备.command"
fi
exec "$WATCHOPEN_ROOT/.runtime/macos-venv/bin/python" "$WATCHOPEN_ROOT/scripts/dashboard.py"
