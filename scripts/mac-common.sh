#!/bin/bash
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
WATCHOPEN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WATCHOPEN_REPO="$WATCHOPEN_ROOT/vendor/accessory-location"
WATCHOPEN_RUNTIME="$WATCHOPEN_ROOT/.runtime"
WATCHOPEN_VENV="$WATCHOPEN_RUNTIME/macos-venv"
if [ "$(uname -s)" != Darwin ]; then
  echo '请在 Mac 系统自带的「终端」运行这个文件。Docker 只能准备文件。' >&2
  exit 1
fi
umask 077
mkdir -p "$WATCHOPEN_RUNTIME" "$WATCHOPEN_ROOT/logs"
if [ "${WATCHOPEN_PREPARING:-0}" != 1 ] && [ ! -x "$WATCHOPEN_VENV/bin/python" ]; then
  echo '请先运行 01-准备.command。' >&2
  exit 1
fi
export PATH="$WATCHOPEN_VENV/bin:$PATH"
export ACCESSORY_MFI_CERT_FILE="$WATCHOPEN_ROOT/identity/offline-mfi/certificate.p7b"
export ACCESSORY_MFI_KEY_FILE="$WATCHOPEN_ROOT/identity/offline-mfi/identity.pk8"
export PYTHONUNBUFFERED=1
