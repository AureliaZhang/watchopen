#!/bin/bash
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
WATCHOPEN_PREPARING=1
source "$(cd "$(dirname "$0")" && pwd)/scripts/mac-common.sh"
case "$(uname -m)" in
  arm64)
    WATCHOPEN_PLATFORM=aarch64-apple-darwin
    WATCHOPEN_SHA=dc3bee4abbb3bac267a3985a23ea7617d19d41ff381dbaf560ba415ad65af68f
    ;;
  x86_64)
    WATCHOPEN_PLATFORM=x86_64-apple-darwin
    WATCHOPEN_SHA=f86836c637333c65bbc7902acc9c49888eef9fbd15dccbc1946b10e30b041073
    ;;
  *) echo '当前 Mac 架构尚未支持。' >&2; exit 1 ;;
esac
WATCHOPEN_ARCHIVE="$WATCHOPEN_ROOT/.bootstrap/uv-$WATCHOPEN_PLATFORM.tar.gz"
if [ ! -f "$WATCHOPEN_ARCHIVE" ]; then
  mkdir -p "$WATCHOPEN_ROOT/.bootstrap"
  echo '下载固定版本的 uv 工具，仅用于本机准备。'
  /usr/bin/curl --proto '=https' --tlsv1.2 -L --fail --show-error \
    --connect-timeout 20 --max-time 180 \
    --output "$WATCHOPEN_ARCHIVE.part" \
    "https://github.com/astral-sh/uv/releases/download/0.9.18/uv-$WATCHOPEN_PLATFORM.tar.gz"
  WATCHOPEN_DOWNLOADED="$(shasum -a 256 "$WATCHOPEN_ARCHIVE.part")"
  if [ "${WATCHOPEN_DOWNLOADED%% *}" != "$WATCHOPEN_SHA" ]; then
    echo '下载的工具包校验失败，已停止。' >&2
    exit 1
  fi
  mv "$WATCHOPEN_ARCHIVE.part" "$WATCHOPEN_ARCHIVE"
fi
WATCHOPEN_OBSERVED="$(shasum -a 256 "$WATCHOPEN_ARCHIVE")"
WATCHOPEN_OBSERVED="${WATCHOPEN_OBSERVED%% *}"
if [ "$WATCHOPEN_OBSERVED" != "$WATCHOPEN_SHA" ]; then
  echo '工具包校验失败，已停止。' >&2
  exit 1
fi
mkdir -p "$WATCHOPEN_RUNTIME/uv"
tar -xzf "$WATCHOPEN_ARCHIVE" -C "$WATCHOPEN_RUNTIME/uv"
WATCHOPEN_UV="$WATCHOPEN_RUNTIME/uv/uv-$WATCHOPEN_PLATFORM/uv"
chmod 755 "$WATCHOPEN_UV"
export UV_CACHE_DIR="$WATCHOPEN_RUNTIME/uv-cache"
export UV_PYTHON_INSTALL_DIR="$WATCHOPEN_RUNTIME/python"
export UV_PROJECT_ENVIRONMENT="$WATCHOPEN_VENV"
echo '准备 Python 与已锁定的依赖。此步骤需要联网下载，定位运行时会禁止 IP 网络。'
cd "$WATCHOPEN_REPO"
"$WATCHOPEN_UV" sync --locked --no-dev --python 3.12 --python-preference only-managed
chmod 755 "$WATCHOPEN_REPO/tools/local_mfi_v3_helper.py"
if [ -f "$ACCESSORY_MFI_CERT_FILE" ] && [ -f "$ACCESSORY_MFI_KEY_FILE" ]; then
  "$WATCHOPEN_VENV/bin/python" "$WATCHOPEN_ROOT/scripts/check-identity.py"
fi
"$WATCHOPEN_VENV/bin/python" -c 'from pymobiledevice3.lockdown import create_using_usbmux; print("USB 服务库加载成功")'
echo '环境准备完成。公开版不附带身份文件，请在面板本地导入后使用。'
