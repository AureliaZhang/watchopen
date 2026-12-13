import http.client
import importlib.util
import json
import tempfile
import shutil
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("watchopen_dashboard", ROOT / "scripts/dashboard.py")
DASHBOARD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DASHBOARD)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.state = DASHBOARD.State(Path(self.directory.name))
        for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
            shutil.copy2(ROOT / name, self.state.root / name)
        self.server, self.token = DASHBOARD.make_server(self.state, ROOT / "ui/index.html")
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join(timeout=2)
        self.directory.cleanup()

    def request(self, path, method="GET", value=None, token=True, origin=True, host=None):
        port = self.server.server_port
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
        headers = {"Host": host or f"127.0.0.1:{port}"}
        if token:
            headers["X-WatchOpen-Token"] = self.token
        if method == "POST":
            headers["Content-Type"] = "application/json"
            if origin:
                headers["Origin"] = f"http://127.0.0.1:{port}"
        body = json.dumps(value or {}) if method == "POST" else None
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        status, content = response.status, response.read()
        connection.close()
        return status, content

    def test_page_has_buttons_and_session_token(self):
        status, content = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn("检查 USB".encode(), content)
        self.assertIn("开始香港定位".encode(), content)
        self.assertIn(self.token.encode(), content)
        self.assertNotIn(b"__WATCHOPEN_TOKEN__", content)

    def test_license_and_attribution_are_available(self):
        self.assertIn(b"GNU GENERAL PUBLIC LICENSE", self.request("/license")[1])
        self.assertIn(b"aur3l14no/accessory-location", self.request("/notices")[1])

    def test_identity_import_requires_token_and_keeps_contents_out_of_status(self):
        from test_identity_import import material
        value = material()
        self.assertEqual(self.request("/api/identity", "POST", value, token=False)[0], 403)
        self.assertFalse((self.state.root / "identity").exists())
        self.assertEqual(self.request("/api/identity", "POST", value)[0], 200)
        status, content = self.request("/api/status")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(content)["identity_ready"])
        self.assertNotIn(value["private_key"].encode(), content)

    def test_start_requires_identity_even_after_usb_check(self):
        self.state.usb_checked = True
        self.assertEqual(self.request("/api/start", "POST")[0], 400)
        self.assertIsNone(self.state.job)

    def test_api_requires_panel_token(self):
        self.assertEqual(self.request("/api/status", token=False)[0], 403)
        self.assertEqual(self.request("/api/status")[0], 200)

    def test_rebinding_host_is_rejected(self):
        self.assertEqual(self.request("/", host="outside.example")[0], 403)

    def test_mutation_requires_matching_origin(self):
        self.assertEqual(self.request("/api/stop", "POST", origin=False)[0], 403)

    def test_identity_and_files_are_not_served(self):
        for path in ("/identity/offline-mfi/identity.pk8", "/../config.json", "/logs/example"):
            self.assertEqual(self.request(path)[0], 404)

    def test_start_requires_usb_check(self):
        self.assertEqual(self.request("/api/start", "POST")[0], 400)
        self.assertIsNone(self.state.job)

    def test_confirmation_requires_actual_user_choices(self):
        self.assertEqual(self.request("/api/confirm", "POST", {})[0], 400)
        value = {"usb_disconnected": True, "real_location_restored": True,
                 "hypertension_notifications_enabled": True}
        self.assertEqual(self.request("/api/confirm", "POST", value)[0], 200)
        record = json.loads((self.state.runtime / "verification.json").read_text())
        self.assertEqual(record["source"], "user_observation")

    def test_stop_uses_current_token_without_saved_pid_kills(self):
        class Process:
            def poll(self):
                return None

        self.state.job = Process()
        self.state.action = "start"
        token = "a" * 32
        (self.state.runtime / "session.json").write_text(json.dumps({"token": token, "pid": 999999}))
        status, _ = self.request("/api/stop", "POST")
        self.assertEqual(status, 200)
        self.assertEqual((self.state.runtime / "stop-request").read_text(), token)


if __name__ == "__main__":
    unittest.main()
