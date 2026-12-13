#!/usr/bin/env python3
"""The real server.py on made-up data, for the Notification Center widget: 127.0.0.1:8793 only.

It serves a throwaway copy of the dashboard (the page, pwa/ and made-up data/) from a temporary folder, with
replies off, and removes that folder when it stops. One thing is its own: each read or widget action counts
as a new scan (only the scan time moves, so saved choices and the widget's tokens stay good). GET /probe says
what reached it (a count of reads and refused actions, and the made-up session ids acted on), for checking the
demo widget by hand. Request logs are off. It never contacts the real dashboard, opens an app or runs the scanner.

    /usr/bin/python3 -I -B tools/widget_fixture.py

Python 3.9+, standard library only.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import signal
import socket
import sys
import tempfile
import threading
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "widget")
PORT = 8793                      # this fixture only; never the dashboard's 8790


def _load_server():
    """The project's server.py by its full path: run with -I, nothing is imported from this folder."""
    spec = importlib.util.spec_from_file_location("sessionbell_server", os.path.join(ROOT, "server.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


server = _load_server()


def _write(path, value):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(tmp, path)


def _moved(item, offset):
    """A card or saved choice with its times moved by offset."""
    return dict(item, **{key: item[key] + offset for key in ("lastActivityAt", "until", "at") if key in item})


def _rebased(fixture, offset):
    status, state = fixture["status"], fixture["state"]
    status = dict(status, generatedAt=status["generatedAt"] + offset,
                  **{key: [_moved(c, offset) for c in status[key]] for key in server.SECTIONS + ("working", "caughtUp")})
    state = dict(state, **{key: {sid: _moved(e, offset) for sid, e in state[key].items()}
                           for key in ("hidden", "pinned")})
    return status, state


class Handler(server.Handler):
    def log_message(self, format, *args):
        pass

    def _scan(self):
        """A simulated scan: the same sessions, seen now."""
        path = server.status_path(self.server.root)
        with self.server.fixture_lock:
            with open(path, encoding="utf-8") as f:
                status = json.load(f)
            status["generatedAt"] = server._now()
            _write(path, status)
        return status

    def do_GET(self):
        path = urlsplit(self.path).path
        if self._host_ok():
            if path == "/probe":
                with self.server.fixture_lock:
                    return self._json({"reads": self.server.reads, "rejected": self.server.rejected,
                                       "actions": self.server.actions})
            if path in ("/widget.json", "/status.json"):
                self._scan()
                if path == "/widget.json":
                    with self.server.fixture_lock:
                        self.server.reads += 1
        return super().do_GET()

    def do_POST(self):
        if urlsplit(self.path).path != "/widget/action":
            return super().do_POST()
        path = server.state_path(self.server.root)
        with self.server.action_lock:            # one at a time, so each save is counted once
            self._scan()
            before, self.answered = server.read_state(path)["hidden"], None
            super().do_POST()
            after = server.read_state(path)["hidden"]
            with self.server.fixture_lock:
                if self.answered != 200:
                    self.server.rejected += 1
                self.server.actions += [{"action": e["kind"], "sessionId": sid}
                                        for sid, e in after.items() if before.get(sid) != e]

    def send_response(self, code, message=None):
        self.answered = code
        super().send_response(code, message)


def _never_send(sid, text):
    raise server.ReplyError("The fixture never types a reply.")


def make_fixture(port: int = PORT) -> server.Server:
    """The real server over a temporary copy, busy.json's dates moved to now. Tests pass 0 for a free port."""
    with open(os.path.join(FIXTURES, "busy.json"), encoding="utf-8") as f:
        fixture = json.load(f)
    status, state = _rebased(fixture, server._now() - fixture["now"])
    root = tempfile.mkdtemp(prefix="sessionbell-widget-fixture-")
    try:
        shutil.copy(os.path.join(ROOT, "index.html"), root)
        shutil.copytree(os.path.join(ROOT, "pwa"), os.path.join(root, "pwa"))
        os.mkdir(os.path.join(root, "data"), 0o700)
        _write(server.status_path(root), status)
        _write(server.state_path(root), state)
        httpd = server.make_server(root, port)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise
    httpd.RequestHandlerClass = Handler
    httpd.reply_sender = _never_send
    httpd.fixture_lock = threading.Lock()
    httpd.action_lock = threading.Lock()
    httpd.reads = 0
    httpd.rejected = 0
    httpd.actions = []
    close = httpd.server_close

    def close_and_remove():
        close()
        shutil.rmtree(root, ignore_errors=True)        # our own temporary folder

    httpd.server_close = close_and_remove
    return httpd


def _occupied(port):
    try:
        with socket.create_connection((server.HOST, port), timeout=0.5):
            return True
    except OSError:
        return False


def main():
    # Never share or replace a listener someone else started.
    if _occupied(PORT):
        print("Port %d is already in use. Nothing was started." % PORT, file=sys.stderr)
        return 1
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))     # so the temporary folder is removed
    httpd = make_fixture()
    print("%s:%d" % (server.HOST, PORT), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
