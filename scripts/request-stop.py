#!/usr/bin/env python3
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Request a stop through a token file; never kill an arbitrary saved PID."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / ".runtime"


def main():
    try:
        record = json.loads((RUNTIME / "session.json").read_text())
    except (OSError, ValueError):
        print("没有正在运行的定位会话。请断开 USB，再在手机地图里确认真实位置。")
        return
    (RUNTIME / "stop-request").write_text(record["token"])
    print("已发出停止请求。等待定位窗口显示「发送进程已结束」，然后断开 USB。")
    print("进程停止不能代替手机地图中的真实位置恢复检查。")


if __name__ == "__main__":
    main()
