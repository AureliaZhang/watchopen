import importlib.util
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("watchopen_session", ROOT / "scripts/run-session.py")
SESSION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SESSION)


class SessionControls(unittest.TestCase):
    def test_configuration_rejects_unbounded_or_invalid_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            original = json.loads((ROOT / "config.json").read_text())
            for key, value in (("duration_seconds", 901), ("latitude", float("nan")),
                               ("interval_seconds", 0), ("longitude", True)):
                path.write_text(json.dumps({**original, key: value}))
                with self.assertRaises(ValueError):
                    SESSION.configuration(path)

    def test_diagnostics_exclude_sensitive_fields(self):
        event = SESSION.public_event({
            "event": "error", "type": "RuntimeError", "detail": "private device identifier",
            "certificate": "private", "signature": "private", "device": "private",
        })
        self.assertEqual(event, {"event": "error", "type": "RuntimeError"})

    def test_error_stops_process(self):
        code = "import time; print('{\"event\":\"error\",\"type\":\"RuntimeError\",\"detail\":\"private\"}', flush=True); time.sleep(30)"
        self.check_monitor(code, False, 10, "error")

    def test_matching_stop_token_stops_owned_process(self):
        self.check_monitor("import time; time.sleep(30)", True, 10, "stop_requested")

    def test_stale_stop_token_cannot_stop_new_session(self):
        with tempfile.TemporaryDirectory() as directory:
            stop = Path(directory) / "stop"
            stop.write_text("old-session")
            process = subprocess.Popen(
                [sys.executable, "-c", "print('{\"event\":\"finished\"}', flush=True)"],
                stdout=subprocess.PIPE, start_new_session=True,
            )
            try:
                events = []
                self.assertEqual(SESSION.monitor(process, stop, "new-session", 5, events.append), 0)
                self.assertNotIn("stop_requested", [event["event"] for event in events])
            finally:
                SESSION.end_group(process)
                process.stdout.close()

    def test_hard_limit_stops_hung_sender(self):
        self.check_monitor("import time; time.sleep(30)", False, 0.1, "stop_requested")

    def test_cleanup_terminates_helper_that_ignores_stop(self):
        child = "import signal,time; signal.signal(signal.SIGINT,signal.SIG_IGN); signal.signal(signal.SIGTERM,signal.SIG_IGN); print('ready',flush=True); time.sleep(30)"
        parent = "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',sys.argv[1]]); time.sleep(30)"
        process = subprocess.Popen([sys.executable, "-c", parent, child], stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            self.assertEqual(process.stdout.readline(), b"ready\n")
            SESSION.end_group(process)
            self.assertIsNotNone(process.poll())
            table = subprocess.check_output(["ps", "-axo", "pgid=,stat="], text=True)
            alive = [line for line in table.splitlines() if line.split()[0] == str(process.pid)
                     and not line.split()[1].startswith("Z")]
            self.assertEqual(alive, [])
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            process.stdout.close()

    def check_monitor(self, code, matching_token, budget, expected):
        with tempfile.TemporaryDirectory() as directory:
            stop = Path(directory) / "stop"
            stop.write_text("current" if matching_token else "stale")
            process = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, start_new_session=True)
            try:
                started = time.monotonic()
                events = []
                SESSION.monitor(process, stop, "current", budget, events.append)
                self.assertIsNotNone(process.poll())
                self.assertLess(time.monotonic() - started, 5)
                self.assertIn(expected, [event["event"] for event in events])
                self.assertNotIn("private", json.dumps(events))
            finally:
                SESSION.end_group(process)
                process.stdout.close()


if __name__ == "__main__":
    unittest.main()
