#!/usr/bin/env python3
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Validate local assets and one prehashed signature without contacting a device."""
import base64
import importlib.util
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils

ROOT = Path(__file__).resolve().parent.parent


def main():
    module_path = ROOT / "vendor/accessory-location/tools/local_mfi_v3_helper.py"
    spec = importlib.util.spec_from_file_location("local_mfi_v3_helper", module_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    os.environ["ACCESSORY_MFI_CERT_FILE"] = str(ROOT / "identity/offline-mfi/certificate.p7b")
    os.environ["ACCESSORY_MFI_KEY_FILE"] = str(ROOT / "identity/offline-mfi/identity.pk8")
    provider = helper.LocalMfiV3()
    provider.handle({"op": "certificate"})
    digest = os.urandom(32)
    response = provider.handle({"op": "sign", "challenge": base64.b64encode(digest).decode()})
    raw = base64.b64decode(response["signature"], validate=True)
    if len(raw) != 64:
        raise ValueError("Unexpected signature length")
    signature = utils.encode_dss_signature(
        int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")
    )
    provider.key.public_key().verify(signature, digest, ec.ECDSA(utils.Prehashed(hashes.SHA256())))
    print("本地证书与私钥匹配；MFi-v3 预哈希签名验证通过，输出为 64 字节 r||s。")
    print("这项检查没有连接 iPhone；设备是否接受证书要在实际连接时确认。")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("本地身份检查失败，已停止：" + type(error).__name__, file=sys.stderr)
        sys.exit(1)
