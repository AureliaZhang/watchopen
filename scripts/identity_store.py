# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Local identity import, without bundled credentials or remote requests."""
import base64
import binascii
import importlib.util
import os
import shutil
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
MAX_BYTES = 16 * 1024


def is_ready(root):
    directory = root / "identity/offline-mfi"
    if directory.is_symlink():
        return False
    try:
        return all(not (directory / name).is_symlink()
                   and 0 < (directory / name).stat().st_size <= MAX_BYTES
                   for name in ("certificate.p7b", "identity.pk8"))
    except OSError:
        return False


def import_identity(root, value):
    data = {}
    for field, name in (("certificate", "certificate.p7b"), ("private_key", "identity.pk8")):
        encoded = value.get(field)
        if not isinstance(encoded, str) or not 0 < len(encoded) <= (MAX_BYTES + 2) // 3 * 4:
            raise ValueError("请选择两个大小不超过 16 KiB 的身份文件。")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("身份文件编码不正确。") from None
        if not 0 < len(raw) <= MAX_BYTES:
            raise ValueError("身份文件大小不正确。")
        data[name] = raw
    spec = importlib.util.spec_from_file_location(
        "watchopen_mfi_validation", PROJECT / "vendor/accessory-location/tools/local_mfi_v3_helper.py"
    )
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    try:
        helper.validate_identity(data["certificate.p7b"], data["identity.pk8"])
    except helper.ProviderError:
        raise ValueError("身份格式或证书与私钥匹配检查失败。") from None
    parent = root / "identity"
    destination = parent / "offline-mfi"
    if parent.is_symlink() or destination.exists() or destination.is_symlink():
        raise ValueError("已有身份文件不会被覆盖，请先备份并移走旧身份目录。")
    runtime = root / ".runtime"
    runtime.mkdir(mode=0o700, exist_ok=True)
    parent.mkdir(mode=0o700, exist_ok=True)
    parent.chmod(0o700)
    temporary = Path(tempfile.mkdtemp(prefix="identity-import-", dir=runtime))
    try:
        for name, raw in data.items():
            fd = os.open(temporary / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as output:
                output.write(raw)
        temporary.chmod(0o700)
        temporary.rename(destination)
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    return {"message": "身份文件已在本机导入，格式和匹配检查通过；是否被 iPhone 接受将在连接时验证。"}
