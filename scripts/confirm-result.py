#!/usr/bin/env python3
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Record the user's actual observations; never infer recovery from process exit."""
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def ask(title):
    return input(title + "（确认后输入 y，未确认直接回车）：").strip().lower() == "y"


def main():
    runtime = ROOT / ".runtime"
    if (runtime / "session.json").exists():
        raise SystemExit("请先运行 04-停止定位.command，等待定位窗口结束，再断开 USB。")
    result = {
        "source": "user_observation",
        "time": datetime.now(UTC).isoformat(),
        "usb_disconnected": ask("已拔掉 iPhone 的 USB 数据线"),
        "real_location_restored": ask("手机地图点击当前位置后，蓝点已回到你真正所在的位置"),
        "hypertension_notifications_enabled": ask("健康 App 的高血压通知页面仍显示已开启"),
    }
    runtime.mkdir(mode=0o700, exist_ok=True)
    (runtime / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    if all(result[k] for k in ("usb_disconnected", "real_location_restored", "hypertension_notifications_enabled")):
        print("已记录你在手机上确认的三项结果；这是人工观察记录。")
    else:
        print("有项目尚未确认；保留为未完成，不会标记开通成功。")


if __name__ == "__main__":
    main()
