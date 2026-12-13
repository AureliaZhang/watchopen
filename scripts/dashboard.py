#!/usr/bin/env python3
# Copyright (C) 2026 AureliaZhang and WatchOpen contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Loopback-only button panel. Sender/helper IP access remains sandbox-denied."""
import json
import secrets
import subprocess
import sys
import threading
from collections import deque
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from identity_store import import_identity, is_ready

ROOT = Path(__file__).resolve().parent.parent


class State:
    def __init__(self, root=ROOT):
        self.root = root
        self.runtime = root / ".runtime"
        self.runtime.mkdir(mode=0o700, exist_ok=True)
        self.lock = threading.RLock()
        self.logs = deque(maxlen=300)
        self.job = None
        self.action = None
        self.usb_checked = False
        self.stop_pending = False
        self.status = "环境已准备，等待连接 iPhone"
        self.next = "用 USB 数据线连接并解锁 iPhone，在 Finder 与手机上完成“信任”，然后点“检查 USB”。"

    def running(self):
        return self.job is not None and self.job.poll() is None

    def read_record(self, name):
        try:
            value = json.loads((self.runtime / name).read_text())
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    def status_data(self):
        with self.lock:
            record = self.read_record("verification.json")
            complete = all(record.get(key) is True for key in (
                "usb_disconnected", "real_location_restored", "hypertension_notifications_enabled",
            ))
            return {
                "status": self.status, "next": self.next, "busy": self.running(),
                "sender_running": self.running() and self.action == "start",
                "usb_checked": self.usb_checked, "logs": list(self.logs),
                "verification_complete": complete, "identity_ready": is_ready(self.root),
            }

    def import_identity(self, value):
        with self.lock:
            if self.running():
                raise ValueError("请先停止当前操作再导入身份。")
            result = import_identity(self.root, value)
            self.status = "身份已导入，等待 USB 检查"
            self.next = "连接、解锁并信任 iPhone，再点检查 USB。"
            self.logs.append("本地身份格式与匹配验证通过。")
            return result

    def launch(self, action):
        commands = {"probe": "02-检查USB.command", "start": "03-开始香港定位.command"}
        if action not in commands:
            raise ValueError("未知操作。")
        with self.lock:
            if self.running():
                raise ValueError("当前操作仍在运行，请等待或点击“停止定位”。")
            if action == "start" and not self.usb_checked:
                raise ValueError("请先完成 USB 检查。")
            if action == "start" and not is_ready(self.root):
                raise ValueError("请先在面板导入身份文件。")
            if action == "start":
                (self.runtime / "verification.json").unlink(missing_ok=True)
            self.stop_pending = False
            self.action = action
            self.status = "正在检查 USB" if action == "probe" else "正在连接并认证"
            self.next = "保持 iPhone 解锁，等待检查结果。" if action == "probe" else "打开 iPhone 地图，点击当前位置，观察蓝点。"
            self.logs.append("开始检查 USB。" if action == "probe" else "开始香港定位会话。")
            self.job = subprocess.Popen(
                ["/bin/bash", str(self.root / commands[action])], cwd=self.root,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                start_new_session=True,
            )
            threading.Thread(target=self.collect, args=(self.job, action), daemon=True).start()
        return {"message": "已开始检查。" if action == "probe" else "已开始，请按下面的手机步骤操作。"}

    def collect(self, process, action):
        try:
            for line in process.stdout:
                line = line.strip()[:4096]
                if not line:
                    continue
                with self.lock:
                    self.logs.append(line)
                    if "认证成功" in line:
                        self.status = "认证通过，等待手机请求定位"
                    elif "已确认收到定位消息" in line:
                        self.status = "正在发送香港定位"
                        self.next = "确认手机地图蓝点到了香港，再在健康 App 完成设置。"
                    elif "发生错误" in line or "失败" in line:
                        self.status = "操作遇到错误，已停下"
                        self.next = "检查下方错误进度，先不要重复启动。"
                    if self.stop_pending:
                        self.send_stop_token()
            code = process.wait()
            with self.lock:
                if action == "probe":
                    self.usb_checked = code == 0
                    self.status = "USB 检查通过" if code == 0 else "USB 检查失败"
                    self.next = "先在手机地图看一下真实位置，再点击“开始香港定位”。" if code == 0 else "确认数据线、解锁和“信任”，再检查错误进度。"
                elif code == 0:
                    self.status = "定位发送已停止"
                    self.next = "拔掉 USB，在手机地图确认真实位置恢复，再检查高血压通知仍开启。"
                else:
                    self.status = "定位会话已停下，需检查错误"
                self.logs.append("操作结束。")
        finally:
            process.stdout.close()

    def send_stop_token(self):
        record = self.read_record("session.json")
        token = record.get("token")
        if isinstance(token, str) and len(token) == 32:
            (self.runtime / "stop-request").write_text(token)
            return True
        return False

    def stop(self):
        with self.lock:
            if not self.running() or self.action != "start":
                return {"message": "定位发送没有运行。请在手机上确认真实位置。"}
            self.stop_pending = True
            self.send_stop_token()
            self.status = "正在停止定位"
            self.next = "等待进度提示发送进程结束，再拔掉 USB。"
            return {"message": "停止请求已发送。请等待定位发送结束。"}

    def confirm(self, value):
        with self.lock:
            if self.running() or (self.runtime / "session.json").exists():
                raise ValueError("请先停止定位并等待进程结束。")
            keys = ("usb_disconnected", "real_location_restored", "hypertension_notifications_enabled")
            if any(value.get(key) is not True for key in keys):
                raise ValueError("请在手机上检查三项结果，确认后勾选。")
            result = {key: True for key in keys}
            result.update(source="user_observation", time=datetime.now(UTC).isoformat())
            (self.runtime / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
            self.status = "已保存你确认的结果"
            return {"message": "已记录：USB 已断开、真实位置已恢复、高血压通知仍开启。来源为你的手机观察。"}

    def close_job(self):
        with self.lock:
            process = self.job if self.running() else None
            action = self.action
        if process is None:
            return True
        if action != "start":
            return False
        self.stop()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            return False
        return True


def make_server(state, html_path):
    token = secrets.token_hex(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send_value(self, value, code=200, content_type="application/json"):
            data = value.encode() if isinstance(value, str) else json.dumps(value, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'none'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(data)
            self.wfile.flush()

        def authorized(self, api=False, mutation=False):
            expected_host = "127.0.0.1:" + str(self.server.server_port)
            if self.headers.get("Host") != expected_host:
                self.send_value({"error": "只允许从本机面板访问。"}, 403)
                return False
            if api and not secrets.compare_digest(self.headers.get("X-WatchOpen-Token", ""), token):
                self.send_value({"error": "请从 WatchOpen 面板操作。"}, 403)
                return False
            if mutation and self.headers.get("Origin") != "http://" + expected_host:
                self.send_value({"error": "操作来源不匹配。"}, 403)
                return False
            return True

        def do_GET(self):
            if not self.authorized(api=self.path.startswith("/api/")):
                return
            if self.path == "/":
                self.send_value(html_path.read_text().replace("__WATCHOPEN_TOKEN__", token), content_type="text/html")
            elif self.path == "/license":
                self.send_value((state.root / "LICENSE").read_text(), content_type="text/plain")
            elif self.path == "/notices":
                self.send_value((state.root / "THIRD_PARTY_NOTICES.md").read_text(), content_type="text/plain")
            elif self.path == "/api/status":
                self.send_value(state.status_data())
            else:
                self.send_value({"error": "页面不存在。"}, 404)

        def do_POST(self):
            if not self.authorized(api=True, mutation=True):
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536 or self.headers.get("Content-Type") != "application/json":
                    raise ValueError("请求格式不正确。")
                value = json.loads(self.rfile.read(length))
                if not isinstance(value, dict):
                    raise ValueError("请求格式不正确。")
                action = self.path.removeprefix("/api/")
                if action == "identity":
                    result = state.import_identity(value)
                elif action in ("probe", "start"):
                    result = state.launch(action)
                elif action == "stop":
                    result = state.stop()
                elif action == "confirm":
                    result = state.confirm(value)
                elif action == "shutdown":
                    closed = state.close_job()
                    self.send_value({"closed": closed, "message": "面板已关闭。" if closed else "正在等待当前操作结束，请稍后再次关闭。"})
                    if closed:
                        threading.Thread(target=self.server.shutdown, daemon=True).start()
                    return
                else:
                    self.send_value({"error": "操作不存在。"}, 404)
                    return
                self.send_value(result)
            except (ValueError, UnicodeError):
                self.send_value({"error": "操作未完成：检查文件格式、是否已有身份，先导入并检查 USB，停止后再确认结果。"}, 400)
            except OSError:
                self.send_value({"error": "本地文件或启动操作失败，请把进度文字告诉我。"}, 500)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    return server, token


def main():
    if sys.platform != "darwin":
        raise SystemExit("请在 Mac 上双击 WatchOpen.app。Docker 负责准备文件。")
    state = State()
    server, _ = make_server(state, ROOT / "ui/index.html")
    url = "http://127.0.0.1:" + str(server.server_port) + "/"
    (state.runtime / "dashboard.json").write_text(json.dumps({"url": url}) + "\n")
    subprocess.run(["/usr/bin/open", url], check=True)
    print("WatchOpen 按钮面板已打开。请保留这个终端窗口。", flush=True)
    print(url, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        if not state.close_job():
            print("请回到定位窗口等待停止完成，并断开 USB。", flush=True)
    finally:
        server.server_close()
        (state.runtime / "dashboard.json").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
