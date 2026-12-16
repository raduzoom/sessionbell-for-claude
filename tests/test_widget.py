"""The widget's view of the dashboard (GET /widget.json). Made-up data only; servers run on free ports."""
from __future__ import annotations

import copy
import http.client
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import server  # noqa: E402

NOW = 1794500000000                      # the fixtures' clock
MIN = 60_000


def fixture(name):
    with open(os.path.join(ROOT, "tests", "fixtures", "widget", name), encoding="utf-8") as f:
        return json.load(f)


def card(sid, ago, state="asked", repo="repo", project="acme", **extra):
    c = {"sessionId": sid, "title": "Made-up " + sid, "state": state, "lastActivityAt": NOW - ago,
         "project": project, "repo": repo, "needs": "Made-up question", "link": "claude://claude.ai/epitaxy/" + sid}
    c.update(extra)
    return c


def status(main=(), scheduled=(), working=(), hidden=(), generated=NOW):
    return {"schema": 1, "generatedAt": generated, "error": None, "projects": [], "main": list(main),
            "scheduled": list(scheduled), "stale": [], "quiet": [], "working": list(working), "hidden": list(hidden),
            "caughtUp": [],
            "counts": {"main": len(main) + len(scheduled), "working": len(working), "hidden": len(hidden)}}


def state(hidden=None, pinned=None):
    return {"version": 1, "hidden": hidden or {}, "pinned": pinned or {}}


def ids(cards):
    return [c["sessionId"] for c in cards]


class ProjectionTests(unittest.TestCase):
    BUSY_IDS = ["local_a", "local_b", "local_c", "local_d", "local_e", "local_f"]

    def test_overlay(self):
        busy = fixture("busy.json")
        cards, working = server.widget_visible(busy["status"], busy["state"], NOW)
        self.assertEqual((len(cards), working), (6, 2))
        self.assertEqual(ids(cards[:5]), ["local_a", "local_b", "local_c", "local_d", "local_e"])
        self.assertEqual(ids(cards), self.BUSY_IDS)
        self.assertEqual([c["section"] for c in cards], ["main"] * 5 + ["scheduled"])
        self.assertEqual([c["pinned"] for c in cards], [False] * 6)

        def visible(hidden=None, pinned=None):
            saved = copy.deepcopy(busy["state"])
            saved["hidden"].update(hidden or {})
            saved["pinned"].update(pinned or {})
            got, count = server.widget_visible(busy["status"], saved, NOW)
            return ids(got), count, {c["sessionId"] for c in got if c["pinned"]}

        snooze = {"kind": "snooze", "until": NOW + MIN, "at": NOW}
        self.assertEqual(visible({"local_a": snooze}), (self.BUSY_IDS[1:], 2, set()))
        self.assertEqual(visible({"local_a": dict(snooze, until=NOW)}), (self.BUSY_IDS, 2, set()))     # ended
        working_a = busy["status"]["working"][0]
        dismissed = {"kind": "dismiss", "lastActivityAt": working_a["lastActivityAt"], "at": NOW}
        self.assertEqual(visible({"local_w1": dismissed}), (self.BUSY_IDS, 1, set()))
        self.assertEqual(visible({"local_w1": dismissed}, {"local_w1": {"at": NOW}})[1], 2)
        self.assertEqual(visible({"local_a": snooze}, {"local_a": {"at": NOW}}),
                         (self.BUSY_IDS, 2, {"local_a"}))                                              # a pin wins
        gone = {"local_archived": {"at": NOW}}
        self.assertEqual(visible({"local_gone": dismissed}, gone), (self.BUSY_IDS, 2, set()))

        # Show again on the dashboard: the hidden card is back in its section before the next scan.
        got, count = server.widget_visible(busy["status"], state(), NOW)
        self.assertEqual((ids(got), count),
                         (["local_a", "local_b", "local_h", "local_c", "local_d", "local_e", "local_f"], 2))

        got, count = server.widget_visible(status(scheduled=[card("local_s", MIN)]), state(), NOW)
        self.assertEqual((ids(got), count), (["local_s"], 0))

    def write(self, root, name, value):
        path = os.path.join(root, "data", name)
        if os.path.isdir(path):
            os.rmdir(path)
        elif os.path.exists(path):
            os.remove(path)
        if value == "a directory":                  # there, but it can't be read
            os.mkdir(path)
        elif value is not None:
            with open(path, "w", encoding="utf-8") as f:
                f.write(value if isinstance(value, str) else json.dumps(value))

    def test_bad_inputs(self):
        root = tempfile.mkdtemp(prefix="widget-test-")
        self.addCleanup(shutil.rmtree, root)
        os.mkdir(os.path.join(root, "data"))
        good = status(main=[card("local_a", MIN)], working=[card("local_w", MIN, "working")])

        def outcome(status_value, state_value=None):
            self.write(root, "status.json", status_value)
            self.write(root, "state.json", state_value)
            try:
                server.widget_inputs(root, NOW)
            except server.WidgetError as e:
                self.assertEqual(e.http_status, 503)
                return e.code
            return "ok"

        def changed(**top):
            return dict(copy.deepcopy(good), **top)

        def counts(**values):
            return changed(counts=dict(good["counts"], **values))

        def with_card(**fields):
            return changed(main=[dict(good["main"][0], **fields)])

        nan = json.dumps(good).replace('"generatedAt": %d' % NOW, '"generatedAt": NaN')
        bad_status = {
            "missing": None, "unreadable": "a directory", "half a file": "{ half", "not an object": "[1]",
            "too deep": "[" * 100_000, "scanner error": changed(error="Made-up scanner error"),
            "schema": changed(schema=2), "a list is missing": {k: v for k, v in good.items() if k != "hidden"},
            "duplicate id": status(main=[card("local_a", MIN), card("local_a", MIN)]),
            "duplicate across lists": status(main=[card("local_a", MIN)],
                                             working=[card("local_a", MIN, "working")]),
            "invalid id": with_card(sessionId="local_../x"), "title": with_card(title=None),
            "state": with_card(state="read"), "project": with_card(project=5), "not a card": changed(main=["x"]),
            "finished state": changed(quiet=[card("local_q", MIN, "asked")]),
            "finished title": changed(caughtUp=[card("local_q", MIN, "read", title=None)]),
            "finished twice": changed(caughtUp=[card("local_a", MIN, "read")]),
            "count main": counts(main=2), "count working": counts(working=0), "count hidden": counts(hidden=1),
            "count null": counts(main=None), "count negative": counts(quiet=-1), "count bool": counts(main=True),
            "no counts": changed(counts={}),
            "future scan": changed(generatedAt=NOW + 1), "no scan time": changed(generatedAt=None), "nan": nan,
            "future activity": with_card(lastActivityAt=NOW + 1), "no activity": with_card(lastActivityAt=0),
            "huge activity": with_card(lastActivityAt=10 ** 400), "text activity": with_card(lastActivityAt="now"),
            "hidden section": changed(hidden=[dict(card("local_h", MIN), section="bogus")],
                                      counts=dict(good["counts"], hidden=1)),
        }
        for name, value in bad_status.items():
            with self.subTest(status=name):
                self.assertEqual(outcome(value), "unavailable")

        entry = {"kind": "snooze", "until": NOW + MIN, "at": NOW}
        bad_state = {
            "unreadable": "a directory", "half a file": "{ half", "not an object": "[1]", "too deep": "[" * 100_000,
            "version": {"version": 2, "hidden": {}}, "hidden": {"version": 1, "hidden": [1]},
            "no hidden": {"version": 1}, "pinned": {"version": 1, "hidden": {}, "pinned": []},
            "kind": state({"local_a": dict(entry, kind="archive")}), "id": state({"nope": entry}),
            "no until": state({"local_a": {"kind": "snooze"}}), "entry": state({"local_a": "x"}),
            "at": state({"local_a": dict(entry, at="x")}), "huge": state({"local_a": dict(entry, until=10 ** 400)}),
            "pin entry": state(pinned={"local_a": True}), "pin id": state(pinned={"nope": {"at": 1}}),
        }
        for name, value in bad_state.items():
            with self.subTest(state=name):
                self.assertEqual(outcome(good, value), "unavailable")

        for value in (None, state(), {"version": 1, "hidden": {}}):       # absent, empty, from before pins
            self.write(root, "status.json", good)
            self.write(root, "state.json", value)
            self.assertEqual(server.widget_inputs(root, NOW)[1], dict(state(), read={}))
        # Read marks (added 2026-12-16): a broken one makes the widget unavailable, like any other entry.
        self.assertEqual(outcome(good, dict(state(), read={"local_a": {"lastActivityAt": "x"}})), "unavailable")
        self.assertEqual(outcome(good, dict(state(), read=[])), "unavailable")
        self.assertEqual(outcome(good, dict(state(), read={"local_a": {"lastActivityAt": NOW, "at": NOW}})), "ok")
        self.assertEqual(outcome(good, state({"local_a": entry}, {"local_w": {"at": NOW}})), "ok")

        self.assertEqual(outcome(status(generated=NOW - 180_000)), "ok")
        self.assertEqual(outcome(status(generated=NOW - 180_001)), "late")

        # A status written before Working existed has neither the list nor its count.
        legacy = {k: v for k, v in status().items() if k != "working"}
        del legacy["counts"]["working"]
        self.assertEqual(outcome(legacy), "ok")
        self.assertEqual(outcome(dict(legacy, counts=dict(legacy["counts"], working=1))), "unavailable")


def tokens(payload):
    return {r["sessionId"]: r["token"] for r in payload["rows"]}


def without_tokens(payload):
    return dict(payload, rows=[{k: v for k, v in r.items() if k != "token"} for r in payload["rows"]])


class ServerCase(unittest.TestCase):
    """The real server over made-up files."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="widget-test-")
        self.addCleanup(shutil.rmtree, self.root)
        os.mkdir(os.path.join(self.root, "data"))
        clock = mock.patch.object(server, "_now", lambda: NOW)
        clock.start()
        self.addCleanup(clock.stop)
        self.busy = fixture("busy.json")
        self.write(self.busy["status"], self.busy["state"])
        self.start()

    def start(self):
        self.httpd = server.make_server(self.root, 0)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def write(self, status_value, state_value=None):
        for name, value in (("status.json", status_value), ("state.json", state_value)):
            path = os.path.join(self.root, "data", name)
            if value is not None:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(value, f)
            elif os.path.exists(path):
                os.remove(path)

    def request(self, path="/widget.json", method="GET", host=None, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.putrequest(method, path, skip_host=True)
        conn.putheader("Host", host or "127.0.0.1:%d" % self.port)
        for k, v in (headers or {}).items():
            conn.putheader(k, v)
        if body is not None:
            conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, data

    def payload(self):
        code, _, body = self.request()
        self.assertEqual(code, 200, body)
        return json.loads(body)

class SummaryTests(ServerCase):
    def test_working_rows_fill_the_free_places(self):
        def shown(needs, working, saved=None):
            main = [card("local_n%d" % i, (i + 1) * MIN) for i in range(needs)]
            busy = [card("local_w%d" % i, (i + 1) * MIN, state="working", doing="Made-up private step")
                    for i in range(working)]
            self.write(status(main=main, working=busy), saved or state())
            payload = self.payload()
            return [r["sessionId"] for r in payload["rows"]], payload["workingRows"], payload["working"]

        needs, rows, count = shown(3, 4)
        self.assertEqual((len(needs), [r["sessionId"] for r in rows], count), (3, ["local_w0", "local_w1"], 4))
        for row in rows:                                                   # a title to open, nothing to press
            self.assertEqual(set(row), {"openId", "sessionId", "title", "pinned"})
            self.assertEqual(row["openId"], server.widget_open_id(row["sessionId"]))
        self.assertEqual(shown(5, 2)[1], [])
        self.assertEqual(shown(7, 2)[1], [])
        self.assertEqual([r["sessionId"] for r in shown(0, 7)[1]], ["local_w%d" % i for i in range(5)])
        dismissed = {"kind": "dismiss", "lastActivityAt": NOW - MIN, "at": NOW}
        rows, count = shown(3, 3, state(hidden={"local_w0": dismissed}))[1:]
        self.assertEqual(([r["sessionId"] for r in rows], count), (["local_w1", "local_w2"], 2))
        untitled = card("local_w9", MIN, state="working", title="\u200b")
        self.write(status(working=[untitled]), state())
        self.assertEqual(self.payload()["workingRows"][0]["title"], "Untitled session")

    def test_finished_rows_take_what_is_still_free(self):
        def finished(sid, ago, state_name="read", **extra):
            return card(sid, ago, state_name, **extra)

        def shown(needs=0, busy=0, quiet=(), caught=(), saved=None, hidden=()):
            data = status(main=[card("local_n%d" % i, (i + 1) * MIN) for i in range(needs)],
                          working=[card("local_w%d" % i, (i + 1) * MIN, "working") for i in range(busy)],
                          hidden=hidden)
            data["quiet"], data["caughtUp"] = list(quiet), list(caught)
            data["counts"]["quiet"], data["counts"]["caughtUp"] = len(quiet), len(caught)
            self.write(data, saved or state())
            return self.payload()["finishedRows"]

        quiet = [finished("local_q1", 3 * MIN, "review_ready"), finished("local_q2", 9 * MIN, "unread")]
        caught = [finished("local_c1", MIN), finished("local_c2", 5 * MIN), finished("local_c3", 20 * MIN)]
        rows = shown(quiet=quiet, caught=caught)                 # one list, newest first, three at most
        self.assertEqual([r["sessionId"] for r in rows], ["local_c1", "local_q1", "local_c2"])
        for row in rows:
            self.assertEqual(set(row), {"openId", "sessionId", "title", "pinned"})
        self.assertEqual(len(shown(2, 2, quiet, caught)), 1)
        self.assertEqual(shown(3, 2, quiet, caught), [])
        self.assertEqual(shown(7, 0, quiet, caught), [])

        dismissed = {"kind": "dismiss", "lastActivityAt": NOW - MIN, "at": NOW}
        rows = shown(caught=caught, saved=state(hidden={"local_c1": dismissed}))
        self.assertEqual([r["sessionId"] for r in rows], ["local_c2", "local_c3"])
        # Show again: the scan still has it under Hidden, the saved choices no longer hide it.
        back = dict(finished("local_h", 2 * MIN), section="caughtUp", hiddenBy={"kind": "dismiss"})
        self.assertEqual([r["sessionId"] for r in shown(hidden=[back])], ["local_h"])
        # A read session leaves after a week unless it is pinned.
        old = finished("local_o", 8 * 24 * 60 * MIN)
        self.assertEqual(shown(caught=[old]), [])
        self.assertEqual([r["sessionId"] for r in shown(quiet=[old], saved=state(pinned={"local_o": {"at": NOW}}))],
                         ["local_o"])

    def test_pins_show_and_lead_the_finished_rows(self):
        data = status(working=[card("local_w1", MIN, "working"), card("local_w2", 2 * MIN, "working")])
        data["quiet"] = [card("local_q%d" % i, i * MIN, "review_ready") for i in (1, 2, 3)]
        data["quiet"] += [card("local_old", 60 * MIN, "read"), card("local_older", 90 * MIN, "read")]
        pins = {sid: {"at": NOW} for sid in ("local_w2", "local_old", "local_older")}
        self.write(data, state(pinned=pins))
        payload = self.payload()
        # Pinned finished sessions come first, newest first among them; working keeps the dashboard's order.
        self.assertEqual([(r["sessionId"], r["pinned"]) for r in payload["finishedRows"]],
                         [("local_old", True), ("local_older", True), ("local_q1", False)])
        self.assertEqual([(r["sessionId"], r["pinned"]) for r in payload["workingRows"]],
                         [("local_w1", False), ("local_w2", True)])

    def test_link_ids_outlive_saves(self):
        def links():
            return {r["sessionId"]: r["openId"] for r in self.payload()["rows"]}

        first, old_tokens = links(), tokens(self.payload())
        self.assertEqual(len(set(first.values())), 5)
        for sid, link in first.items():
            self.assertRegex(link, r"\A[0-9a-f]{64}\Z")
            self.assertNotEqual(link, old_tokens[sid])
        headers = {"Origin": "http://127.0.0.1:%d" % self.port, "Content-Type": "application/json"}
        save = b'{"action":"restore","sessionId":"local_none"}'
        self.assertEqual(self.request("/state", "POST", body=save, headers=headers)[0], 200)
        self.assertEqual(links(), first)                                   # a save elsewhere
        busy = copy.deepcopy(self.busy["status"])
        busy["main"][0].update(needs="Another made-up question", title="Renamed", lastActivityAt=NOW - 1)
        self.write(busy, self.busy["state"])
        self.assertEqual(links()["local_a"], first["local_a"])             # the session moved on
        self.write(self.busy["status"], self.busy["state"])
        self.start()                                                       # a restart
        self.assertEqual(links(), first)
        # It opens, nothing more: it is no action token.
        headers = {"Origin": "http://127.0.0.1:%d" % self.port, "Content-Type": "application/json"}
        body = json.dumps({"action": "dismiss", "token": first["local_a"]}).encode("ascii")
        self.assertEqual(self.request("/widget/action", "POST", body=body, headers=headers)[0], 409)
        with open(os.path.join(self.root, "data", "state.json"), encoding="utf-8") as f:
            self.assertNotIn("local_a", json.load(f)["hidden"])

    def test_wire(self):
        code, headers, body = self.request()
        payload = json.loads(body)
        self.assertEqual(code, 200)
        self.assertEqual(without_tokens(payload), without_tokens(fixture("summary.json")))
        self.assertEqual(headers["cache-control"], "no-store")
        self.assertNotIn("access-control-allow-origin", headers)
        self.assertEqual(set(payload), {"schema", "generatedAt", "total", "working", "rows",
                                        "workingRows", "finishedRows"})
        self.assertIs(type(payload["generatedAt"]), int)
        for row in payload["rows"]:
            self.assertEqual(set(row), {"token", "openId", "sessionId", "title", "state", "lastActivityAt", "pinned"})
            self.assertRegex(row["token"], r"\A[0-9a-f]{64}\Z")
        foreign_host = self.request(host="evil.example")[0]
        self.write(None)
        missing_status, _, body = self.request()
        self.assertEqual((foreign_host, missing_status), (403, 503))
        self.assertEqual(json.loads(body), {"error": "unavailable"})
        self.write(dict(self.busy["status"], generatedAt=NOW - 180_001))
        code, _, body = self.request()
        self.assertEqual((code, json.loads(body)), (503, {"error": "late"}))

    def test_nothing_private_crosses(self):
        secret = "SENTINEL"
        busy = copy.deepcopy(self.busy["status"])
        for c in busy["main"] + busy["scheduled"] + busy["working"]:
            c.update(needs=secret, link=secret, doing=secret, project=secret, cwd=secret)
        busy.update(folders=[{"path": secret}], projects=[{"id": secret, "name": secret}])
        self.write(busy, self.busy["state"])
        self.assertNotIn(secret.encode(), self.request()[2])
        self.write(dict(busy, error=secret))
        code, _, body = self.request()
        self.assertEqual((code, json.loads(body)), (503, {"error": "unavailable"}))

    def test_titles_are_made_safe(self):
        titles = ["A\ud800B\x00\x1b\n\t C\u2028D  ", "y" * 161, " \n\x07 ", "Cafe\u0301"]
        self.write(status(main=[card("local_t%d" % i, (i + 1) * MIN, title=t) for i, t in enumerate(titles)]))
        self.assertEqual([r["title"] for r in self.payload()["rows"]],
                         ["A\ufffdB C D", "y" * 160, "Untitled session", "Caf\u00e9"])

    def test_logs_withhold_widget_requests(self):
        secret = "SENTINEL"
        log = io.StringIO()
        with mock.patch.object(sys, "stderr", log):
            self.assertEqual(self.request("/widget.json?x=" + secret, host="evil.example")[0], 403)
            self.assertEqual(self.request("/widget/" + secret)[0], 404)
            self.assertEqual(self.request("/widget.json?x=" + secret, method="OPTIONS")[0], 405)
            with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
                sock.sendall(("GET /widget.json?" + secret + " extra words HTTP/1.1\r\n\r\n").encode())
                while sock.recv(4096):
                    pass
        self.assertIn("widget request", log.getvalue())
        self.assertNotIn(secret, log.getvalue())

    def test_unexpected_failure_says_only_unavailable(self):
        log = io.StringIO()
        with mock.patch.object(server, "widget_inputs", side_effect=RuntimeError("SENTINEL")):
            with mock.patch.object(sys, "stderr", log):
                code, _, body = self.request()
        self.assertEqual((code, json.loads(body)), (503, {"error": "unavailable"}))
        self.assertIn("RuntimeError", log.getvalue())
        self.assertNotIn("SENTINEL", log.getvalue())

    def test_lookalikes(self):
        def labels(*cards):
            made = [card("local_%d" % i, (i + 1) * MIN, title=t, repo=r) for i, (t, r) in enumerate(cards)]
            cards_now, _ = server.widget_visible(status(main=made), state(), NOW)
            return [row.get("folder") for row in server.widget_rows(self.httpd, cards_now)]

        long = "Made-up very long title "          # 24 characters: the endings differ only past the limit
        self.assertEqual(len(long), 24)
        self.assertEqual(labels((long + "one", "alpha"), (long + "two", "beta"), ("Unique", "gamma")),
                         ["alpha", "beta", None])
        self.assertEqual(labels(("Same Title", "alpha"), ("same title", "beta")), ["alpha", "beta"])
        self.assertEqual(labels(("Same", "web"), ("Same", "web")), ["web", "web"])        # still ambiguous
        self.assertEqual(labels(("Same", None), ("Same", "")), [None, None])
        self.assertEqual(labels(("Same", "alpha (worktree)"), ("Same", "b" * 30)), ["alpha", "b" * 24])
        self.assertEqual(labels(("Same", "/Users/made-up/x"), ("Same", "~/x"), ("Same", "a\\b"), ("Same", "..")),
                         [None, None, None, None])

    def test_invisible_characters_dont_hide_lookalikes(self):
        def shown(*titles):
            made = [card("local_%d" % i, (i + 1) * MIN, title=t, repo="r%d" % i) for i, t in enumerate(titles)]
            cards_now, _ = server.widget_visible(status(main=made), state(), NOW)
            return server.widget_rows(self.httpd, cards_now)

        # Zero-width space, soft hyphen, a direction mark: each pair looks the same on screen.
        for other in ("Fix\u200b login bug", "Fix lo\u00adgin bug", "Fix login bug\u202c",
                      "\u200b" * 30 + "Fix login bug", "Fix \u2060 login bug"):
            with self.subTest(other=ascii(other)):
                self.assertEqual([r.get("folder") for r in shown("Fix login bug", other)], ["r0", "r1"])
        # The title itself keeps them (emoji are joined with one), unless there's nothing else to see.
        joined = "\U0001F469\u200d\U0001F4BB pairing"
        self.assertEqual([r["title"] for r in shown(joined, "\u200b\u202e")], [joined, "Untitled session"])

    def test_revision_scope(self):
        original = tokens(self.payload())
        self.write(dict(self.busy["status"], generatedAt=NOW - 1000), self.busy["state"])
        later_scan = tokens(self.payload())
        self.assertEqual(original, later_scan)

        def with_a(**fields):
            busy = copy.deepcopy(self.busy["status"])
            busy["main"][0].update(fields)
            self.write(busy, self.busy["state"])
            return tokens(self.payload())["local_a"]

        for name, value in (("needs", "Another made-up question"), ("lastActivityAt", NOW - 1),
                            ("title", "Renamed"), ("state", "stuck"), ("repo", "elsewhere"), ("project", "globex")):
            with self.subTest(changed=name):
                self.assertNotEqual(original["local_a"], with_a(**{name: value}))

        saved = copy.deepcopy(self.busy["state"])
        saved["pinned"]["local_a"] = {"at": NOW}
        self.write(self.busy["status"], saved)
        self.assertNotEqual(original["local_a"], tokens(self.payload())["local_a"])

        moved = copy.deepcopy(self.busy["status"])
        moved["scheduled"].insert(0, moved["main"].pop(0))
        self.write(moved, self.busy["state"])
        rows = server.widget_visible(moved, self.busy["state"], NOW)[0]
        changed = {r["sessionId"]: server.widget_token(self.httpd.widget_key, self.httpd.widget_revision, r)
                   for r in rows}
        self.assertNotEqual(original["local_a"], changed["local_a"])

        self.write(self.busy["status"], self.busy["state"])
        self.assertEqual(tokens(self.payload()), original)
        code = self.request("/state", "POST", body=b'{"action":"restore","sessionId":"local_none"}',
                            headers={"Origin": "http://127.0.0.1:%d" % self.port, "Content-Type": "application/json"})[0]
        self.assertEqual(code, 200)
        after_write = tokens(self.payload())
        for sid in original:
            self.assertNotEqual(original[sid], after_write[sid], sid)

        self.write(self.busy["status"], self.busy["state"])
        self.start()                                            # a restart: a new key
        for sid, token in tokens(self.payload()).items():
            self.assertNotIn(token, (original[sid], after_write[sid]), sid)


class ActionTests(ServerCase):
    """POST /widget/action: one save for one click on an unchanged row, and nothing for anything else."""

    HOUR = 60 * MIN

    def setUp(self):
        super().setUp()
        self.now = NOW
        clock = mock.patch.object(server, "_now", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)

    @property
    def origin(self):
        return "http://127.0.0.1:%d" % self.port

    def post(self, body, path="/widget/action", method="POST", host=None, headers=None):
        sent = {"Origin": self.origin, "Content-Type": "application/json"}
        sent.update(headers or {})
        raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        return self.request(path, method, host=host, body=raw,
                            headers={k: v for k, v in sent.items() if v is not None})

    def act(self, action, token):
        code, _, raw = self.post({"action": action, "token": token})
        return code, json.loads(raw)

    def saved(self):
        with open(os.path.join(self.root, "data", "state.json"), encoding="utf-8") as f:
            return json.load(f)

    def state_bytes(self):
        with open(os.path.join(self.root, "data", "state.json"), "rb") as f:
            return f.read()

    def shown(self):
        return [r["sessionId"] for r in self.payload()["rows"]]

    def test_round_trip(self):
        self.assertEqual(self.act("snooze", tokens(self.payload())["local_a"]), (200, {"ok": True}))
        until = self.saved()["hidden"]["local_a"]["until"]
        self.assertEqual(until, NOW + 3600000)
        next_ids = self.shown()
        self.assertEqual((next_ids[0], next_ids[-1]), ("local_b", "local_f"))
        self.now = until - 1
        self.write(dict(self.busy["status"], generatedAt=self.now), self.saved())
        self.assertNotIn("local_a", self.shown())
        self.now = until
        self.write(dict(self.busy["status"], generatedAt=self.now), self.saved())
        self.assertIn("local_a", self.shown())

        # A dismissal keeps the card's own time, fraction and all.
        self.now = NOW
        made = copy.deepcopy(self.busy["status"])
        made["main"][0]["lastActivityAt"] = 1794499999999.5
        self.write(made, self.busy["state"])
        self.assertEqual(self.act("dismiss", tokens(self.payload())["local_a"])[0], 200)
        entry = self.saved()["hidden"]["local_a"]
        saved_last = entry["lastActivityAt"]
        self.assertEqual((entry["kind"], saved_last), ("dismiss", 1794499999999.5))
        self.assertNotIn("local_a", self.shown())                      # unchanged activity: still hidden
        made["main"][0]["lastActivityAt"] = 1794499999999.75
        self.now = NOW + MIN
        self.write(dict(made, generatedAt=self.now), self.saved())
        self.assertIn("local_a", self.shown())                         # newer activity: back

        # Show again on the dashboard brings it back before the next scan.
        self.write(self.busy["status"], self.busy["state"])
        self.now = NOW
        self.assertEqual(self.act("dismiss", tokens(self.payload())["local_b"])[0], 200)
        self.assertNotIn("local_b", self.shown())
        self.assertEqual(self.post({"action": "restore", "sessionId": "local_b"}, path="/state")[0], 200)
        self.assertIn("local_b", self.shown())

    def test_stale_and_concurrent(self):
        real_write, writes = server.write_state, []

        def counting(value, path):
            writes.append(path)
            real_write(value, path)

        token = tokens(self.payload())["local_a"]
        barrier, codes = threading.Barrier(2), []

        def click():
            barrier.wait(5)
            codes.append(self.act("dismiss", token)[0])

        with mock.patch.object(server, "write_state", counting):
            threads = [threading.Thread(target=click) for _ in range(2)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(10)
        self.assertEqual(sorted(codes), [200, 409])
        self.assertEqual(len(writes), 1)

        def refused(name, change=None, code=409, error="changed"):
            """A token taken before change, sent after it, saves nothing."""
            with self.subTest(name):
                self.now = NOW
                self.write(self.busy["status"], self.busy["state"])
                old = tokens(self.payload())["local_a"]
                if change:
                    change()
                before = self.state_bytes()
                self.assertEqual(self.act("snooze", old), (code, {"error": error}))
                self.assertEqual(self.state_bytes(), before)

        def card_a(**fields):
            made = copy.deepcopy(self.busy["status"])
            made["main"][0].update(fields)
            return lambda: self.write(made, self.busy["state"])

        def choice(**entry):
            made = copy.deepcopy(self.busy["state"])
            for key, value in entry.items():
                made[key]["local_a"] = value
            return lambda: self.write(self.busy["status"], made)

        def removed():
            made = copy.deepcopy(self.busy["status"])
            made["main"].pop(0)
            made["counts"]["main"] -= 1
            self.write(made, self.busy["state"])

        def dashboard(action):
            return lambda: self.assertEqual(
                self.post({"action": action, "sessionId": "local_none"}, path="/state")[0], 200)

        def later():
            self.now = NOW + server.LATE_AFTER_MS + 1

        refused("question", card_a(needs="Another made-up question"))
        refused("activity", card_a(lastActivityAt=NOW - 1))
        refused("pinned", choice(pinned={"at": NOW}))
        refused("restored", dashboard("restore"))
        refused("hidden", choice(hidden={"kind": "snooze", "until": NOW + self.HOUR, "at": NOW}))
        refused("removed", removed)
        refused("restarted", self.start)
        refused("late scan", later, 503, "late")

        # A fresh token for a pinned row is refused too: the widget never unpins.
        self.now = NOW
        choice(pinned={"at": NOW})()
        before = self.state_bytes()
        self.assertEqual(self.act("dismiss", tokens(self.payload())["local_a"])[0], 409)
        self.assertEqual(self.state_bytes(), before)

        # A state file it can't read is never written over.
        self.write(self.busy["status"], self.busy["state"])
        old = tokens(self.payload())["local_a"]
        with open(os.path.join(self.root, "data", "state.json"), "wb") as f:
            f.write(b"{broken")
        self.assertEqual(self.act("snooze", old), (503, {"error": "unavailable"}))
        self.assertEqual(self.state_bytes(), b"{broken")

        # A failed disk write is no success, and the token stays good for the retry.
        self.write(self.busy["status"], self.busy["state"])
        old, revision, before = tokens(self.payload())["local_a"], self.httpd.widget_revision, self.state_bytes()
        with mock.patch.object(server, "write_state", side_effect=OSError("made-up disk failure")), \
                mock.patch.object(sys, "stderr", io.StringIO()) as log:
            self.assertEqual(self.act("snooze", old), (503, {"error": "unavailable"}))
        self.assertNotIn("made-up disk failure", log.getvalue())
        self.assertEqual((self.httpd.widget_revision, self.state_bytes()), (revision, before))
        self.assertEqual(self.act("snooze", old)[0], 200)

        # No state file yet is a normal start.
        self.write(self.busy["status"])
        self.assertEqual(self.act("snooze", tokens(self.payload())["local_a"])[0], 200)

    def test_lookalikes_are_not_acted_on(self):
        def rows(*repos):
            made = [card("local_%d" % i, (i + 1) * MIN, title="Made-up twin", repo=r) for i, r in enumerate(repos)]
            self.write(status(main=made), state())
            return self.payload()["rows"]

        for repos in (("web", "web"), ("web", "Web"), ("web", None)):
            with self.subTest(repos=repos):
                for row in rows(*repos):
                    before = self.state_bytes()
                    self.assertEqual(self.act("dismiss", row["token"]), (409, {"error": "changed"}))
                    self.assertEqual(self.state_bytes(), before)
        self.assertEqual(self.act("dismiss", rows("alpha", "beta")[0]["token"])[0], 200)

    def test_http_guards(self):
        sent = []
        self.httpd.reply_sender = lambda sid, text: sent.append(sid)
        token = tokens(self.payload())["local_a"]
        good = {"action": "snooze", "token": token}
        raw = json.dumps(good).encode("utf-8")
        before = self.state_bytes()

        def no_length():
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            conn.putrequest("POST", "/widget/action", skip_host=True)
            for key, value in (("Host", "127.0.0.1:%d" % self.port), ("Origin", self.origin),
                               ("Content-Type", "application/json")):
                conn.putheader(key, value)
            conn.endheaders()
            code = conn.getresponse().status
            conn.close()
            return code

        codes = [self.post(good, host="evil.example")[0],
                 self.post(good, headers={"Origin": None})[0],
                 self.post(good, headers={"Origin": "http://evil.example"})[0],
                 self.post(good, headers={"Content-Type": "text/plain"})[0],
                 no_length(),
                 self.post(raw + b" " * (2049 - len(raw)))[0],
                 self.post(good, method="OPTIONS")[0],
                 self.post(b"{nope")[0]]
        self.assertEqual(codes, [403, 403, 403, 415, 411, 413, 405, 400])

        twice = b'{"action":"dismiss","action":"snooze","token":"%s"}' % token.encode("ascii")
        for name, body in (("extra member", dict(good, sessionId="local_a")), ("missing token", {"action": "snooze"}),
                           ("repeated key", twice), ("short token", dict(good, token="abc")),
                           ("uppercase token", dict(good, token=token.upper())), ("number token", dict(good, token=1)),
                           ("list action", dict(good, action=["snooze"])), ("unpin", dict(good, action="unpin")),
                           ("restore", dict(good, action="restore")), ("reply", dict(good, action="reply")),
                           ("an array", [good])):
            with self.subTest(name):
                self.assertEqual(self.post(body)[0], 400)
        self.assertEqual(self.post(good, path="/widget/action?action=dismiss")[0], 400)
        self.assertEqual(self.state_bytes(), before)
        self.assertEqual(sent, [])
        self.assertEqual(self.act("snooze", token)[0], 200)            # the same token, sent properly
        self.assertEqual(sent, [])


if __name__ == "__main__":
    unittest.main()
