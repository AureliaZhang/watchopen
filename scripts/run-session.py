#!/usr/bin/env python3
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Run one bounded, local-only USB session, with a separate stop-file channel."""
import fcntl
import json
import math
import os
import re
import selectors
import signal
import subprocess
import sys
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def configuration(path):
    value = json.loads(path.read_text())
    for key, minimum, maximum in (
        ("latitude", -90, 90),
        ("longitude", -180, 180),
        ("duration_seconds", 1, 900),
        ("interval_seconds", 1, 60),
    ):
        number = value[key]
        if isinstance(number, bool) or not isinstance(number, (int, float)):
            raise ValueError("Invalid configuration: " + key)
        if not math.isfinite(number) or not minimum <= number <= maximum:
            raise ValueError("Configuration out of range: " + key)
    return value


def public_event(value):
    """Retain protocol state and sizes; exclude raw identities and device identifiers."""
    allowed = {
        "event", "transport", "control_session", "identifier", "parameters", "sentences",
        "count", "attempt", "identified", "authenticated", "location_packets_acknowledged",
        "phone_location_verified", "type",
    }
    result = {key: item for key, item in value.items() if key in allowed}
    detail = value.get("detail", "")
    if value.get("event") == "error" and isinstance(detail, str):
        for prefix in (
            "Accessory authentication failed", "Identification rejected:",
            "Peer reset the iAP2 link", "Peer did not acknowledge data",
            "No iAP2 SYN acknowledgement", "Local identity operation failed",
        ):
            if detail.startswith(prefix):
                result["detail"] = prefix.rstrip(":")
                break
    return result


def end_group(process):
    """Close the entire process group created for this session, including its helper."""
    def group_active():
        # An exited parent can leave a helper behind. Zombies cannot send location.
        result = subprocess.run(
            ["ps", "-axo", "pgid=,stat="], capture_output=True, text=True, timeout=2,
        )
        if result.returncode:
            raise RuntimeError("Unable to inspect the owned sender process group")
        for line in result.stdout.splitlines():
            fields = line.split()
            if len(fields) == 2 and fields[0] == str(process.pid) and not fields[1].startswith("Z"):
                return True
        return False

    for sig, seconds in ((signal.SIGINT, 4), (signal.SIGTERM, 2), (signal.SIGKILL, 1)):
        if not group_active():
            process.wait(timeout=1)
            return
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            process.wait()
            return
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if not group_active():
                process.wait(timeout=1)
                return
            time.sleep(0.05)
    raise RuntimeError("The sender did not stop within its cleanup budget")


def monitor(process, stop_path, token, budget, on_event, interrupted=None):
    interrupted = interrupted or threading.Event()
    started = time.monotonic()
    buffer = b""
    stopping = False
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        while True:
            try:
                requested = stop_path.read_text() == token
            except FileNotFoundError:
                requested = False
            if not stopping and (requested or interrupted.is_set() or time.monotonic() - started > budget):
                stopping = True
                on_event({"event": "stop_requested"})
                end_group(process)
            ready = selector.select(0.1)
            if ready:
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    break
                buffer += chunk
                if len(buffer) > 262144:
                    raise RuntimeError("The sender exceeded its diagnostic buffer limit")
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    try:
                        value = json.loads(line)
                    except (ValueError, UnicodeError):
                        on_event({"event": "unstructured_diagnostic_suppressed"})
                        continue
                    if isinstance(value, dict):
                        event = public_event(value)
                        on_event(event)
                        if value.get("event") == "error" and not stopping:
                            stopping = True
                            end_group(process)
            elif process.poll() is not None:
                break
    if process.poll() is None:
        end_group(process)
    return process.wait()


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temporary.chmod(0o600)
    temporary.replace(path)


def main():
    if sys.platform != "darwin":
        raise SystemExit("请在 Mac 原生终端运行；Docker 只用于准备和测试。")
    os.umask(0o077)
    config = configuration(ROOT / "config.json")
    runtime = ROOT / ".runtime"
    runtime.mkdir(mode=0o700, exist_ok=True)
    log_directory = ROOT / "logs"
    log_directory.mkdir(mode=0o700, exist_ok=True)
    record_path = runtime / "session.json"
    stop_path = runtime / "stop-request"
    token = uuid.uuid4().hex
    state = {"authenticated": False, "packets_acknowledged": 0, "error": False}
    messages = {
        "device_connected": "USB 已连接。",
        "link_ready": "iAP2 链路已建立。",
        "identification_accepted": "iPhone 已接受配件识别。",
        "authentication_succeeded": "iPhone 已确认本地 MFi 认证成功。",
        "location_requested": "手机已请求定位；请打开 iPhone 的地图并点击当前位置。",
        "stop_requested": "正在停止定位发送并关闭连接……",
        "interrupted": "已收到中止信号。",
        "finished": "定位会话计时结束。",
    }
    lock_file = (runtime / "session.lock").open("a")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock_file.close()
        raise SystemExit("已有定位会话运行。请先运行 04-停止定位.command。")
    process = None
    interrupted = threading.Event()
    previous_handler = signal.signal(signal.SIGINT, lambda *_: interrupted.set())
    previous_term = signal.signal(signal.SIGTERM, lambda *_: interrupted.set())
    log_path = log_directory / (datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-session.jsonl")
    status = 1
    try:
        stop_path.unlink(missing_ok=True)
        atomic_json(record_path, {"token": token, "pid": os.getpid(), "started": datetime.now(UTC).isoformat()})
        repo = ROOT / "vendor/accessory-location"
        environment = os.environ.copy()
        environment["PATH"] = str(Path(sys.executable).parent) + os.pathsep + environment.get("PATH", "")
        environment["ACCESSORY_MFI_CERT_FILE"] = str(ROOT / "identity/offline-mfi/certificate.p7b")
        environment["ACCESSORY_MFI_KEY_FILE"] = str(ROOT / "identity/offline-mfi/identity.pk8")
        command = [
            "/usr/bin/sandbox-exec", "-f", str(repo / "tools/local-only.sb"),
            sys.executable, "-m", "accessory_location.cli", "send", "--transport", "usb",
            "--auth-helper", str(repo / "tools/local_mfi_v3_helper.py"),
            "--latitude", str(config["latitude"]), "--longitude", str(config["longitude"]),
            "--duration", str(config["duration_seconds"]), "--interval", str(config["interval_seconds"]),
        ]
        print(f"准备发送香港定位，最长 {config['duration_seconds']} 秒。", flush=True)
        print("定位发送与认证进程禁止 IP 网络；手机地图是否移动需实际检查。", flush=True)
        with log_path.open("w") as log:
            def on_event(event):
                log.write(json.dumps(event, ensure_ascii=False) + "\n")
                log.flush()
                name = event.get("event")
                if name in messages:
                    print(messages[name], flush=True)
                if name == "authentication_succeeded":
                    state["authenticated"] = True
                elif name == "location_link_acknowledged":
                    state["packets_acknowledged"] = event.get("count", 0)
                    print(f"手机已确认收到定位消息：{event.get('count', 0)} 次。请观察地图蓝点。", flush=True)
                elif name == "error":
                    state["error"] = True
                    error_type = re.sub(r"[^A-Za-z0-9_]", "", str(event.get("type", "UnknownError")))[:80]
                    print("发生错误，已停止继续操作：" + error_type, flush=True)
                    if "detail" in event:
                        print(event["detail"], flush=True)
                    print("把这几行文字发给我，我会根据错误继续处理。", flush=True)
            process = subprocess.Popen(
                command, cwd=repo, env=environment, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, start_new_session=True,
            )
            status = monitor(process, stop_path, token, config["duration_seconds"] + 60, on_event, interrupted)
    finally:
        try:
            if process is not None:
                end_group(process)
        finally:
            atomic_json(runtime / "last-result.json", {
                **state,
                "sender_running": bool(process is not None and process.poll() is None),
                "phone_location_verified": False,
                "real_location_restored": False,
                "hypertension_notifications_verified": False,
                "exit_code": status,
                "verification_source": "not_yet_observed_on_phone",
            })
            record_path.unlink(missing_ok=True)
            stop_path.unlink(missing_ok=True)
            signal.signal(signal.SIGINT, previous_handler)
            signal.signal(signal.SIGTERM, previous_term)
            lock_file.close()
    print("发送进程已结束。请拔掉 USB，回到手机地图确认真实位置。", flush=True)
    print("然后在健康 App 确认高血压通知仍开启，再运行 05-确认恢复.command。", flush=True)
    return 1 if state["error"] else max(0, status)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError) as error:
        print("启动或停止失败：" + type(error).__name__, file=sys.stderr)
        print("请把错误文字发给我；暂时不要重复启动。", file=sys.stderr)
        sys.exit(1)
