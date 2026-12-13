#!/usr/bin/env python3
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Open and close CarKit; do not load an identity or send coordinates."""
import asyncio
import sys

from pymobiledevice3.lockdown import create_using_usbmux


async def probe():
    phone = None
    service = None
    try:
        phone = await create_using_usbmux(connection_type="USB", autopair=False)
        print("USB 配对连接成功。", flush=True)
        service = await phone.start_lockdown_service("com.apple.carkit.service")
        print("CarKit 服务打开成功。没有进行认证或发送定位。", flush=True)
    finally:
        operations = [obj.close() for obj in (service, phone) if obj is not None]
        outcomes = await asyncio.gather(*operations, return_exceptions=True)
        if any(isinstance(item, BaseException) for item in outcomes):
            raise RuntimeError("CarKit probe cleanup failed")


if __name__ == "__main__":
    try:
        asyncio.run(asyncio.wait_for(probe(), 30))
        print("检查结束，连接已关闭。")
    except KeyboardInterrupt:
        print("检查已中止。")
    except Exception as error:
        print("USB 检查失败，已停止：" + type(error).__name__, file=sys.stderr)
        print("请确认 USB 数据线、iPhone 已解锁，并在 Finder 与手机上完成「信任」。", file=sys.stderr)
        sys.exit(1)
