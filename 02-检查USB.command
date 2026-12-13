#!/bin/bash
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/scripts/mac-common.sh"
/usr/bin/sandbox-exec -f "$WATCHOPEN_REPO/tools/local-only.sb" \
  "$WATCHOPEN_VENV/bin/python" "$WATCHOPEN_ROOT/scripts/probe-usb.py"
