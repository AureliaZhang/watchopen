#!/bin/bash
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/scripts/mac-common.sh"
exec "$WATCHOPEN_VENV/bin/python" "$WATCHOPEN_ROOT/scripts/run-session.py"
