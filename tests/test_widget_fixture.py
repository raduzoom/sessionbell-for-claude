"""The fake widget service: made-up data, its own port, and nothing real touched."""
from __future__ import annotations

import builtins
import http.client
import importlib.util
import inspect
import io
import json
import os
import socket
import subprocess
import threading
import unittest
import webbrowser
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "widget")
CLOCK_MS = 1794500000000


def load_fixture_module():
    spec = importlib.util.spec_from_file_location("widget_fixture", os.path.join(ROOT, "tools", "widget_fixture.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FixtureTests(unittest.TestCase):
    def guard(self):
        """Record any launch or contact with the live dashboard, and refuse reads of the real data folder."""
        real_calls = []
        data_dir = os.path.join(ROOT, "data") + os.sep
        real_open, real_connect = io.open, socket.socket.connect

        def guarded_open(file, *args, **kwargs):
            if isinstance(file, (str, os.PathLike)) and os.path.abspath(os.fspath(file)).startswith(data_dir):
                raise PermissionError("the test may not touch the real data folder")
            return real_open(file, *args, **kwargs)

        def guarded_connect(sock, address):
            if isinstance(address, tuple) and address[1] == 8790:
                real_calls.append(("connect", address))
                raise ConnectionRefusedError("the test may not contact the live dashboard")
            return real_connect(sock, address)

        patches = [mock.patch.object(builtins, "open", guarded_open), mock.patch.object(io, "open", guarded_open),
                   mock.patch.object(socket.socket, "connect", guarded_connect)]
        for target, name in ((subprocess, "run"), (subprocess, "Popen"), (os, "system"), (webbrowser, "open")):
            patches.append(mock.patch.object(target, name, lambda *a, _n=name, **k: real_calls.append((_n, a))))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        return real_calls

    def start(self):
        """The fixture on a free port, with a clock the test moves. Returns (module, server, request)."""
        fixture = load_fixture_module()
        self.now = CLOCK_MS
        clock = mock.patch.object(fixture.server, "_now", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        httpd = fixture.make_fixture(0)
        self.addCleanup(httpd.server_close)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.shutdown)
        port = httpd.server_address[1]

        def request(method, path, body=None, origin=None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            headers = {"Content-Type": "application/json"} if body is not None else {}
            if origin:
                headers["Origin"] = origin
            if origin == "own":
                headers["Origin"] = "http://127.0.0.1:%d" % port
            conn.request(method, path, body=body, headers=headers)
            resp = conn.getresponse()
            data = resp.read()
            conn.close()
            return resp.status, data

        return fixture, httpd, request

    def test_isolated(self):
        real_calls = self.guard()
        fixture, httpd, request = self.start()

        def summary():
            code, raw = request("GET", "/widget.json")
            self.assertEqual(code, 200, raw)
            return json.loads(raw)

        default_port = inspect.signature(fixture.make_fixture).parameters["port"].default
        first = summary()
        self.assertEqual((httpd.server_address[0], default_port, first["total"]), ("127.0.0.1", 8793, 6))
        with open(os.path.join(FIXTURES, "summary.json"), encoding="utf-8") as f:
            wire = json.load(f)

        def plain(payload):
            return dict(payload, rows=[dict(r, token=None) for r in payload["rows"]])

        self.assertEqual(plain(first), plain(wire))

        action = json.dumps({"action": "snooze", "token": first["rows"][0]["token"]})
        bad_origin, _ = request("POST", "/widget/action", action, "http://example.invalid")
        valid_dummy, reply = request("POST", "/widget/action", action, "own")
        self.assertEqual((bad_origin, valid_dummy), (403, 200))
        self.assertEqual(json.loads(reply), {"ok": True})
        # The real route saved it in the throwaway copy's own state file.
        self.assertEqual(json.loads(request("GET", "/state.json")[1])["hidden"]["local_a"]["kind"], "snooze")
        self.assertEqual(request("POST", "/widget/action", action, "own")[0], 409)      # already gone

        # The fake change is kept: the sixth session fills the opening.
        after = summary()
        self.assertEqual([r["sessionId"] for r in after["rows"]],
                         ["local_b", "local_c", "local_d", "local_e", "local_f"])
        self.assertEqual(after["total"], 5)
        # What a manual check reads: counts and made-up ids only.
        probe = json.loads(request("GET", "/probe")[1])
        self.assertEqual(probe, {"reads": 2, "rejected": 2,
                                 "actions": [{"action": "snooze", "sessionId": "local_a"}]})
        self.assertEqual(real_calls, [])

    def test_real_handler_on_a_throwaway_copy(self):
        real_calls = self.guard()
        fixture, httpd, request = self.start()
        root = httpd.root
        self.assertFalse(os.path.realpath(root).startswith(os.path.realpath(ROOT)))
        self.assertNotIn("Dropbox", root)
        self.assertFalse([n for n in os.listdir(root) if n.startswith("config")])
        self.assertEqual(request("GET", "/")[0], 200)                                  # the dashboard shell
        reply = json.dumps({"sessionId": "local_a", "text": "made-up"})
        self.assertEqual(request("POST", "/reply", reply, "own")[0], 403)              # replies stay off
        with self.assertRaises(fixture.server.ReplyError):
            httpd.reply_sender("local_a", "made-up")

        # A saved choice goes through the real server, and survives the simulated scans that follow.
        choice = json.dumps({"action": "dismiss", "sessionId": "local_b", "lastActivityAt": CLOCK_MS - 25 * 60_000})
        self.assertEqual(request("POST", "/state", choice, "own")[0], 200)
        self.now = CLOCK_MS + 10 * 60_000                                             # well past "late"
        for _ in range(2):
            code, raw = request("GET", "/widget.json")
            self.assertEqual(code, 200, raw)
            payload = json.loads(raw)
            self.assertEqual((payload["generatedAt"], payload["total"]), (self.now, 5))
            self.assertNotIn("local_b", [r["sessionId"] for r in payload["rows"]])
        self.assertEqual(json.loads(request("GET", "/status.json")[1])["generatedAt"], self.now)

        httpd.shutdown()
        httpd.server_close()
        self.assertFalse(os.path.exists(root))
        self.assertEqual(real_calls, [])

if __name__ == "__main__":
    unittest.main()
