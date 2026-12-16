"""The page re-applies state.json itself (Phase 4); its hide rule and sort must match the scanner's.

Runs the page's own functions (cut out of index.html) in Node on made-up cards and compares them with
scanner.py. Skipped when Node isn't installed: Node is a test tool here, never part of the dashboard."""
from __future__ import annotations

import json
import os
import random
import re
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import scanner  # noqa: E402
import server  # noqa: E402

NODE = shutil.which("node") or ("/usr/local/bin/node" if os.path.exists("/usr/local/bin/node") else None)
NOW = 1794500000000
H = 3600_000
DAY = 24 * H


def page_functions():
    with open(os.path.join(HERE, "index.html"), encoding="utf-8") as f:
        page = f.read()
    helpers = [re.search(r"  function %s\(.*?\n" % name, page).group(0) for name in ("num", "own")]
    rule = page[page.index("  var SNOOZE_MAX_MS"):page.index("  var loadSeq = 0;")]
    return "".join(helpers) + rule


def run_page(script_body, data):
    js = page_functions() + "\nvar DATA = " + json.dumps(data) + ";\n" + script_body
    out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=20, check=True)
    return json.loads(out.stdout)


def card(sid, last, state="asked"):
    return {"sessionId": sid, "title": "Made-up " + sid, "state": state, "lastActivityAt": last}


CASES = [
    ({"kind": "snooze", "until": NOW + H}, NOW - H),
    ({"kind": "snooze", "until": NOW}, NOW - H),                       # ended exactly now
    ({"kind": "snooze", "until": NOW - 1}, NOW - H),
    ({"kind": "snooze", "until": NOW + 8 * DAY}, NOW - H),             # the cap itself
    ({"kind": "snooze", "until": NOW + 8 * DAY + 1}, NOW - H),         # beyond the cap
    ({"kind": "snooze", "until": "tomorrow"}, NOW - H),
    ({"kind": "snooze"}, NOW - H),
    ({"kind": "dismiss", "lastActivityAt": NOW - H}, NOW - H),         # unchanged since
    ({"kind": "dismiss", "lastActivityAt": NOW - H}, NOW - H + 1),     # newer activity
    ({"kind": "dismiss", "lastActivityAt": NOW - H + 0.5}, NOW - H),   # fractional
    ({"kind": "dismiss", "lastActivityAt": None}, NOW - H),
    ({"kind": "dismiss"}, NOW - H),
    ({"kind": "archive", "until": NOW + H}, NOW - H),
    ("not an entry", NOW - H),
    (None, NOW - H),
]


def widget_status(main=(), scheduled=(), working=(), hidden=(), quiet=(), caught=()):
    return {"schema": 1, "generatedAt": NOW, "error": None, "main": list(main), "scheduled": list(scheduled),
            "stale": [], "quiet": list(quiet), "working": list(working), "hidden": list(hidden),
            "caughtUp": list(caught)}


def widget_cases():
    """(status, state) pairs: small fixed sizes, then 300 random ones with tied times, worktrees, the same folder
    name in two projects, hidden cards to restore, pins, and live and ended hide entries."""
    def made(n):
        return widget_status(main=[dict(card("local_n%d" % i, NOW - H - i), project="p", repo="r%d" % i)
                                   for i in range(n)])
    cases = [(made(n), {"version": 1, "hidden": {}, "pinned": {}}) for n in (0, 1, 5, 6, 9)]
    rng = random.Random(20261213)
    repos = ["web", "web (worktree)", "api", "docs", "", None]
    for case in range(300):
        lists = {"main": [], "scheduled": [], "working": [], "hidden": [], "quiet": [], "caught": []}
        hidden, pinned, reads = {}, {}, {}
        for i in range(rng.randrange(0, 12)):
            sid = "local_%d_%d" % (case, i)
            section = rng.choice(["main"] * 6 + ["scheduled"] * 2 + ["working"] * 2)
            state_name = "working" if section == "working" else rng.choice(["asked", "stuck", "blocked"])
            last = NOW - rng.choice([1, 2, 3]) * H                                  # ties on purpose
            c = dict(card(sid, last, state_name), project=rng.choice(["one", "two", None]), repo=rng.choice(repos))
            if rng.random() < 0.3:
                where = rng.choice([section, section, "stale"])       # quiet holds only finished ones
                lists["hidden"].append(dict(c, section=where, hiddenBy={"kind": "dismiss"}))
            else:
                lists[section].append(c)
            entry = rng.choice([None, None, None, {"kind": "snooze", "until": NOW + H},
                                {"kind": "snooze", "until": NOW - 1}, {"kind": "dismiss", "lastActivityAt": last},
                                {"kind": "dismiss", "lastActivityAt": last - 1}])
            if entry:
                hidden[sid] = entry
            if rng.random() < 0.1:
                pinned[sid] = {"at": NOW}
        # Finished sessions, with their own times: the page and the widget must agree on their order too.
        for i in range(rng.randrange(0, 6)):
            sid = "local_f%d_%d" % (case, i)
            where = rng.choice(["quiet", "caught"])
            last = NOW - rng.choice([1, 2, 3, 200]) * H - i                        # 200 h: over a week
            c = dict(card(sid, last, "read" if where == "caught" else rng.choice(["review_ready", "unread"])),
                     project="one", repo=rng.choice(repos))
            if rng.random() < 0.3:
                section = "caughtUp" if where == "caught" else "quiet"
                lists["hidden"].append(dict(c, section=section, hiddenBy={"kind": "dismiss"}))
            else:
                lists[where].append(c)
            if rng.random() < 0.3:
                hidden[sid] = {"kind": "dismiss", "lastActivityAt": last - rng.choice([0, 1])}
            if rng.random() < 0.1:
                pinned[sid] = {"at": NOW}
            if rng.random() < 0.3:                                          # Mark read (2026-12-16)
                reads[sid] = {"lastActivityAt": last - rng.choice([0, 1]), "at": NOW}
        cases.append((widget_status(**lists), {"version": 1, "hidden": hidden, "pinned": pinned, "read": reads}))
    return cases


@unittest.skipUnless(NODE, "node isn't installed")
class PageRuleTests(unittest.TestCase):
    def test_hidden_by_matches_the_scanner(self):
        cards, states = [], []
        for i, (entry, last) in enumerate(CASES):
            c = card("local_r%d" % i, last)
            st = {"version": 1, "hidden": {} if entry is None else {c["sessionId"]: entry}}
            cards.append(c)
            states.append(st)
        js = ("var now = %d; console.log(JSON.stringify(DATA.cards.map(function (c, i) {"
              " return hiddenBy(c, DATA.states[i], now); })));" % NOW)
        got = run_page(js, {"cards": cards, "states": states})
        want = [scanner.hidden_by(c, st, NOW) for c, st in zip(cards, states)]
        for case, g, w in zip(CASES, got, want):
            self.assertEqual(g, w, case)

    def test_apply_state_matches_the_scanner_split_and_sort(self):
        now = scanner_now = NOW
        lists = {
            "main": [card("local_m1", now - 3 * H, "unread"), card("local_m2", now - H), card("local_m3", now - 2 * H)],
            "scheduled": [card("local_s1", now - H, "blocked")],
            "stale": [card("local_t1", now - 9 * DAY)],
            "quiet": [card("local_q1", now - H, "review_ready")],
        }
        state = {"version": 1, "hidden": {
            "local_m2": {"kind": "snooze", "until": now + H, "at": now},
            "local_s1": {"kind": "dismiss", "lastActivityAt": now - H, "at": now},
            "local_q1": {"kind": "dismiss", "lastActivityAt": now - 2 * H, "at": now},   # changed since
        }}
        # What the scanner would write with no state (all visible), as the page receives it ...
        raw = {k: [dict(c) for c in v] for k, v in lists.items()}
        raw.update({"hidden": [], "working": [card("local_w1", now, "working")], "error": None})
        # ... and what it writes with the state: the page must reach the same split from the raw one.
        want = {"hidden": []}
        for section, cs in lists.items():
            visible = []
            for c in cs:
                by = scanner.hidden_by(c, state, scanner_now)
                if by:
                    want["hidden"].append(dict(c, section=section, hiddenBy=by))
                else:
                    visible.append(c)
            want[section] = scanner._sort(visible)
        want["hidden"] = scanner._sort(want["hidden"])
        js = ("Date.now = function () { return %d; };"
              "var out = applyState(DATA.raw, DATA.state);"
              "console.log(JSON.stringify(out));" % NOW)
        got = run_page(js, {"raw": raw, "state": state})
        for key in ("main", "scheduled", "stale", "quiet", "hidden"):
            self.assertEqual(got[key], want[key], key)
        self.assertEqual(got["working"], raw["working"])

        # Restoring brings scanner-hidden cards back to their own section (Undo, Show again).
        hidden_raw = dict(raw, **{k: want[k] for k in ("main", "scheduled", "stale", "quiet", "hidden")})
        got = run_page(js, {"raw": hidden_raw, "state": {"version": 1, "hidden": {}}})
        for key in ("main", "scheduled", "stale", "quiet"):
            self.assertEqual(got[key], scanner._sort([dict(c) for c in lists[key]]), key)
        self.assertEqual(got["hidden"], [])


    def test_is_pinned_matches_the_scanner(self):
        states = [{"pinned": {"local_a": {"at": 1}}}, {"pinned": {"local_a": True}}, {"pinned": ["local_a"]},
                  {"pinned": None}, {}, None, {"pinned": {"local_b": {}}}]
        js = "console.log(JSON.stringify(DATA.map(function (st) { return isPinned('local_a', st); })));"
        got = run_page(js, states)
        self.assertEqual(got, ["local_a" in scanner.pinned_ids(st or {}) for st in states])

    def test_apply_state_pins_in_place_and_unpins_at_once(self):
        raw = {"main": [card("local_m1", NOW - H), card("local_m2", NOW - 2 * H)],
               "scheduled": [], "stale": [],
               "quiet": [card("local_q1", NOW - H, "unread"), dict(card("local_r1", NOW - 3 * H, "read"), pinned=True)],
               "working": [card("local_w1", NOW, "working")],
               "hidden": [dict(card("local_h1", NOW - 3 * H), section="main", hiddenBy={"kind": "dismiss"})],
               "caughtUp": [card("local_c1", NOW - 2 * H, "read"), card("local_c2", NOW - 5 * H, "read")],
               "error": None}
        state = {"version": 1, "pinned": {sid: {"at": NOW} for sid in ("local_m2", "local_w1", "local_h1", "local_r1", "local_c2")},
                 "hidden": {"local_h1": {"kind": "dismiss", "lastActivityAt": NOW, "at": NOW}}}
        js = ("Date.now = function () { return %d; };"
              "function ids(l) { return l.map(function (c) { return [c.sessionId, c.pinned === true]; }); }"
              "function all(o) { return {main: ids(o.main), quiet: ids(o.quiet), working: ids(o.working), hidden: ids(o.hidden),"
              " caughtUp: ids(o.caughtUp)}; }"
              "console.log(JSON.stringify({a: all(applyState(DATA.raw, DATA.state)),"
              " b: all(applyState(DATA.raw, {version: 1, hidden: {}, pinned: {}}))}));" % NOW)
        got = run_page(js, {"raw": raw, "state": state})
        # Pinned: same sections and order, a pin flag, and a pinned hidden card comes back to its section.
        # A pinned caught-up card joins the read ones at the end of Quieter.
        self.assertEqual(got["a"], {"main": [["local_m1", False], ["local_m2", True], ["local_h1", True]],
                                    "quiet": [["local_q1", False], ["local_r1", True], ["local_c2", True]],
                                    "working": [["local_w1", True]], "hidden": [], "caughtUp": [["local_c1", False]]})
        # Unpinned: flags go, and the read card moves to Caught up (newest first), as the next scan would.
        self.assertEqual(got["b"], {"main": [["local_m1", False], ["local_m2", False], ["local_h1", False]],
                                    "quiet": [["local_q1", False]], "working": [["local_w1", False]], "hidden": [],
                                    "caughtUp": [["local_c1", False], ["local_r1", False], ["local_c2", False]]})

    def test_apply_state_caught_up_matches_the_scanner_window_and_cap(self):
        week = scanner.CAUGHT_UP_MS
        reads = [dict(card("local_p%d" % i, NOW - week + i, "read"), pinned=True) for i in range(3)]
        reads.append(dict(card("local_old", NOW - week - 1, "read"), pinned=True))
        raw = {"main": [], "scheduled": [], "stale": [], "quiet": reads, "working": [], "hidden": [], "error": None,
               "caughtUp": [card("local_c%d" % i, NOW - H - i, "read") for i in range(scanner.CAUGHT_UP_MAX)]}
        js = ("Date.now = function () { return %d; };"
              "var o = applyState(DATA, {version: 1, hidden: {}, pinned: {}});"
              "console.log(JSON.stringify(o.caughtUp.map(function (c) { return c.sessionId; })));" % NOW)
        got = run_page(js, raw)
        self.assertEqual(len(got), scanner.CAUGHT_UP_MAX)
        self.assertEqual(got[-1], "local_c%d" % (scanner.CAUGHT_UP_MAX - 1))
        self.assertNotIn("local_old", got)
        self.assertNotIn("local_p0", got)        # past the cap: the 50 newer ones come first
        # Without the cap in the way: a week old stays, a millisecond more leaves.
        got = run_page(js, dict(raw, caughtUp=[]))
        self.assertEqual(got, ["local_p2", "local_p1", "local_p0"])     # local_p0: exactly a week

    def test_apply_state_dismissed_working_matches_the_scanner(self):
        # Added 2026-11-21: Dismiss on a working card hides it until it has new activity; Show again restores it.
        raw = {"main": [], "scheduled": [], "stale": [], "quiet": [], "caughtUp": [], "error": None,
               "working": [card("local_w1", NOW - H, "working"), card("local_w2", NOW - 2 * H, "working")],
               "hidden": [dict(card("local_w3", NOW - 3 * H, "working"), section="working", hiddenBy={"kind": "dismiss"})]}
        dismissed = {"version": 1, "pinned": {}, "hidden": {
            "local_w1": {"kind": "dismiss", "lastActivityAt": NOW - H, "at": NOW},
            "local_w2": {"kind": "dismiss", "lastActivityAt": NOW - 3 * H, "at": NOW},    # active since
            "local_w3": {"kind": "dismiss", "lastActivityAt": NOW - 3 * H, "at": NOW}}}
        js = ("Date.now = function () { return %d; };"
              "function ids(l) { return l.map(function (c) { return [c.sessionId, c.section || null]; }); }"
              "function two(o) { return {working: ids(o.working), hidden: ids(o.hidden)}; }"
              "console.log(JSON.stringify({a: two(applyState(DATA.raw, DATA.state)),"
              " b: two(applyState(DATA.raw, {version: 1, hidden: {}, pinned: {}}))}));" % NOW)
        got = run_page(js, {"raw": raw, "state": dismissed})
        self.assertEqual(got["a"], {"working": [["local_w2", None]],
                                    "hidden": [["local_w1", "working"], ["local_w3", "working"]]})
        self.assertEqual(got["b"], {"working": [["local_w1", None], ["local_w2", None], ["local_w3", None]], "hidden": []})
        hid = [sid for sid, last in (("local_w1", NOW - H), ("local_w2", NOW - 2 * H), ("local_w3", NOW - 3 * H))
               if scanner.hidden_by({"sessionId": sid, "lastActivityAt": last}, dismissed, NOW)]
        self.assertEqual(hid, ["local_w1", "local_w3"])

    def test_apply_state_dismissed_caught_up_matches_the_scanner(self):
        # Added 2026-11-18: Dismiss on a caught-up card moves it to Hidden; Show again brings it back.
        raw = {"main": [], "scheduled": [], "stale": [], "quiet": [], "working": [], "error": None,
               "caughtUp": [card("local_c1", NOW - H, "read"), card("local_c2", NOW - 2 * H, "read")],
               "hidden": [dict(card("local_c3", NOW - 3 * H, "read"), section="caughtUp", hiddenBy={"kind": "dismiss"})]}
        dismissed = {"version": 1, "pinned": {}, "hidden": {
            "local_c1": {"kind": "dismiss", "lastActivityAt": NOW - H, "at": NOW},
            "local_c3": {"kind": "dismiss", "lastActivityAt": NOW - 3 * H, "at": NOW}}}
        js = ("Date.now = function () { return %d; };"
              "function ids(l) { return l.map(function (c) { return [c.sessionId, c.section || null]; }); }"
              "function two(o) { return {caughtUp: ids(o.caughtUp), hidden: ids(o.hidden), quiet: ids(o.quiet)}; }"
              "console.log(JSON.stringify({a: two(applyState(DATA.raw, DATA.state)),"
              " b: two(applyState(DATA.raw, {version: 1, hidden: {}, pinned: {}}))}));" % NOW)
        got = run_page(js, {"raw": raw, "state": dismissed})
        self.assertEqual(got["a"], {"caughtUp": [["local_c2", None]], "quiet": [],
                                    "hidden": [["local_c1", "caughtUp"], ["local_c3", "caughtUp"]]})
        self.assertEqual(got["b"], {"caughtUp": [["local_c1", None], ["local_c2", None], ["local_c3", None]],
                                    "hidden": [], "quiet": []})
        # The scanner splits the same sessions the same way.
        sessions = [{"sessionId": sid, "lastActivityAt": last} for sid, last in
                    (("local_c1", NOW - H), ("local_c2", NOW - 2 * H), ("local_c3", NOW - 3 * H))]
        hid = [c["sessionId"] for c in (dict(s, state="read") for s in sessions) if scanner.hidden_by(c, dismissed, NOW)]
        self.assertEqual(hid, ["local_c1", "local_c3"])

    def test_rank_matches_the_scanner(self):
        # Review and Unread share a rank (2026-12-16): Quieter is newest first, whichever state.
        self.assertEqual(run_page("console.log(JSON.stringify(RANK));", None), scanner.RANK)
        self.assertEqual(scanner.RANK["review_ready"], scanner.RANK["unread"])

    def test_marked_read_matches_the_scanner(self):
        # Added 2026-12-16: Mark read makes an Unread or Review card read until the session has new activity.
        entries = [{"lastActivityAt": NOW - H}, {"lastActivityAt": NOW - H - 1}, {"lastActivityAt": NOW - H + 0.5},
                   {"lastActivityAt": "x"}, {"lastActivityAt": None}, {}, True, None]
        states = ["unread", "review_ready", "asked", "stuck", "blocked", "working", "read"]
        pairs = [(e, st) for e in entries for st in states]
        js = ("console.log(JSON.stringify(DATA.map(function (p) {"
              " var st = p[0] === null ? {} : {read: {local_a: p[0]}};"
              " return markedRead({sessionId: 'local_a', state: p[1], lastActivityAt: %d}, st); })));" % (NOW - H))
        got = run_page(js, pairs)
        want = [scanner.marked_read("local_a", NOW - H, st, {} if e is None else {"read": {"local_a": e}})
                for e, st in pairs]
        self.assertEqual(got, want)
        self.assertEqual(sum(want), 4)                      # two good entries times two markable states
        self.assertEqual(scanner.MARKABLE, server.MARKABLE)

    def test_apply_state_marked_read_goes_to_caught_up_or_stays_pinned(self):
        raw = {"main": [card("local_m1", NOW - H)], "scheduled": [], "stale": [], "working": [], "error": None,
               "quiet": [card("local_q1", NOW - H, "unread"), card("local_q2", NOW - 2 * H, "review_ready"),
                         card("local_q3", NOW - 3 * H, "unread")],
               "hidden": [dict(card("local_q4", NOW - 4 * H, "unread"), section="quiet", hiddenBy={"kind": "dismiss"})],
               "caughtUp": [card("local_c1", NOW - 90 * 60_000, "read")]}
        state = {"version": 1, "pinned": {"local_q2": {"at": NOW}},
                 "hidden": {"local_q4": {"kind": "dismiss", "lastActivityAt": NOW - 4 * H, "at": NOW}},
                 "read": {sid: {"lastActivityAt": NOW, "at": NOW} for sid in ("local_m1", "local_q1", "local_q2", "local_q4")}}
        js = ("Date.now = function () { return %d; };"
              "function ids(l) { return l.map(function (c) { return [c.sessionId, c.state, c.section || null]; }); }"
              "var o = applyState(DATA.raw, DATA.state);"
              "console.log(JSON.stringify({main: ids(o.main), quiet: ids(groupQuiet(o.quiet)), caughtUp: ids(o.caughtUp),"
              " hidden: ids(o.hidden)}));" % NOW)
        got = run_page(js, {"raw": raw, "state": state})
        self.assertEqual(got, {
            "main": [["local_m1", "asked", None]],                         # Needs you ignores the mark
            "quiet": [["local_q3", "unread", None], ["local_q2", "read", None]],   # pinned: last, as read
            "caughtUp": [["local_q1", "read", None], ["local_c1", "read", None]],
            "hidden": [["local_q4", "read", "caughtUp"]]})                 # dismissed and read: Show again -> Caught up

        # Folder pills (2026-12-02): same-folder rows in a section move together; worktrees join their folder.
    def test_folder_key(self):
        cases = ["gutenberg-writer", "gutenberg-writer (worktree)", "  my-blog  ", "", None, 42]
        got = run_page("console.log(JSON.stringify(DATA.map(function (r) { return folderKey({repo: r}); })));", cases)
        self.assertEqual(got, ["gutenberg-writer", "gutenberg-writer", "my-blog", "", "", ""])

    def test_group_by_folder_moves_same_folder_rows_together(self):
        repos = ["a", "b", "a (worktree)", "", "c", "b", "", "a"]
        cards = [{"sessionId": "s%d" % i, "repo": r} for i, r in enumerate(repos)]
        got = run_page("console.log(JSON.stringify(groupByFolder(DATA).map(function (c) { return c.sessionId; })));", cards)
        self.assertEqual(got, ["s0", "s2", "s7", "s1", "s5", "s3", "s4", "s6"])

    def test_group_by_folder_keeps_an_empty_list_and_its_input(self):
        got = run_page("groupByFolder(DATA); console.log(JSON.stringify([groupByFolder([]), DATA]));",
                       [{"sessionId": "x", "repo": "b"}, {"sessionId": "y", "repo": "a"}, {"sessionId": "z", "repo": "b"}])
        self.assertEqual(got[0], [])
        self.assertEqual([c["sessionId"] for c in got[1]], ["x", "y", "z"])

    def test_group_by_folder_keeps_same_named_folders_of_two_projects_apart(self):
        cards = [{"sessionId": "a1", "project": "client-a", "repo": "website"},
                 {"sessionId": "b1", "project": "client-b", "repo": "website"},
                 {"sessionId": "a2", "project": "client-a", "repo": "website (worktree)"}]
        got = run_page("console.log(JSON.stringify(groupByFolder(DATA).map(function (c) { return c.sessionId; })));", cards)
        self.assertEqual(got, ["a1", "a2", "b1"])

    def test_group_quiet_keeps_read_cards_last(self):
        # A pinned card you've read stays at the end of Quieter (Pinned, 2026-11-15), even beside its folder.
        cards = [{"sessionId": "q1", "repo": "a", "state": "unread"}, {"sessionId": "q2", "repo": "b", "state": "review_ready"},
                 {"sessionId": "q3", "repo": "a", "state": "unread"}, {"sessionId": "r1", "repo": "b", "state": "read"},
                 {"sessionId": "r2", "repo": "c", "state": "read"}, {"sessionId": "r3", "repo": "b", "state": "read"}]
        got = run_page("console.log(JSON.stringify(groupQuiet(DATA).map(function (c) { return c.sessionId; })));", cards)
        self.assertEqual(got, ["q1", "q3", "q2", "r1", "r3", "r2"])

    def test_pill_marks_end_a_group_before_a_row_without_a_folder(self):
        cards = [{"repo": "a"}, {"repo": "a"}, {"repo": ""}, {"repo": ""}, {"repo": "b"}, {"repo": "c"}, {}]
        got = run_page("console.log(JSON.stringify([pillMarks(DATA, ''), pillMarks([{}], groupKey({repo: 'a'})),"
                       " pillMarks([{repo: 'a'}], groupKey({repo: 'a'}))]));", cards)
        self.assertEqual(got[0], ["pill", "", "gap", "", "pill", "pill", "gap"])
        self.assertEqual(got[1], ["gap"])
        self.assertEqual(got[2], [""])

    # The pill's + (2026-12-03): the folder from status.json "folders" with the row's project and folder name.
    def test_folder_of_finds_the_group_folder(self):
        folders = [{"folder": "/u/a/website", "name": "website", "project": "client-a"},
                   {"folder": "/u/b/website", "name": "website", "project": "client-b"},
                   {"folder": "/u/old/website", "name": "website", "project": "client-b"},
                   {"folder": "/u/x/notes", "name": "notes", "project": None}]
        cards = [{"project": "client-b", "repo": "website (worktree)"}, {"project": "client-a", "repo": "website"},
                 {"repo": "notes"}, {"project": None, "repo": "notes"}, {"project": "client-c", "repo": "website"},
                 {"project": "client-a", "repo": ""}, {"project": "client-a"}]
        got = run_page("console.log(JSON.stringify(DATA.cards.map(function (c) { var f = folderOf(c, DATA.folders);"
                       " return f ? f.folder : null; }).concat([folderOf({repo: 'notes'}, undefined)])));",
                       {"cards": cards, "folders": folders})
        self.assertEqual(got, ["/u/b/website", "/u/a/website", "/u/x/notes", "/u/x/notes", None, None, None, None])

    def test_pill_color_takes_only_a_known_colour_from_projects_json(self):
        projects = [{"color": "lavender"}, {"color": "clay"}, {"color": "Lavender"}, {"color": "red"}, {"color": 3},
                    {"color": "__proto__"}, {"color": "constructor"}, {}, None]
        got = run_page("console.log(JSON.stringify(DATA.map(pillColor)));", projects)
        self.assertEqual(got, ["lavender", "clay", "slate", "slate", "slate", "slate", "slate", "slate", "slate"])

    def test_widget_week_matches_the_scanner(self):
        self.assertEqual(server.CAUGHT_UP_MS, scanner.CAUGHT_UP_MS)

    def test_widget_matches_page(self):
        """The server's widget list is the page's All-projects "Needs you" list: same ids, order and counts."""
        statuses, states = zip(*widget_cases())
        js = ("Date.now = function () { return %d; };"
              "console.log(JSON.stringify(DATA.statuses.map(function (d, i) {"
              " var out = applyState(d, DATA.states[i]);"
              " var all = groupByFolder(out.main).concat(out.scheduled).map(function (c) { return c.sessionId; });"
              " var busy = groupByFolder(out.working).map(function (c) { return c.sessionId; });"
              " var done = out.quiet.concat(out.caughtUp).sort(function (a, b) { return (!!b.pinned - !!a.pinned) || b.lastActivityAt - a.lastActivityAt; })"
              " .map(function (c) { return c.sessionId; });"
              " return [all.slice(0, 5), all, out.working.length, busy, done]; })));" % NOW)
        pages = run_page(js, {"statuses": statuses, "states": states})
        for number, (status, state, page) in enumerate(zip(statuses, states, pages)):
            cards, working = server.widget_visible(status, state, NOW)
            got = [c["sessionId"] for c in cards]
            with self.subTest(case=number):
                self.assertEqual((got[:5], len(got), working), (page[0], len(page[1]), page[2]))
                self.assertEqual(got, page[1])
                lists = server.widget_lists(status, state, NOW)
                self.assertEqual([c["sessionId"] for c in lists[1]], page[3])
                self.assertEqual([c["sessionId"] for c in lists[2]], page[4])
        sizes = {len(page[1]) for page in pages}
        self.assertTrue({0, 1, 5}.issubset(sizes) and max(sizes) > 6, sizes)

    def test_widget_hide_and_pin_rules_match_the_scanner(self):
        for i, (entry, last) in enumerate(CASES):
            c = card("local_r%d" % i, last)
            st = {"version": 1, "hidden": {} if entry is None else {c["sessionId"]: entry}, "pinned": {}}
            shown, _ = server.widget_visible(widget_status(main=[c]), st, NOW)
            self.assertEqual(not shown, scanner.hidden_by(c, st, NOW) is not None, (entry, last))
        for pinned in ({"local_a": {"at": 1}}, {"local_a": True}, {"local_b": {}}, {}):
            st = {"version": 1, "hidden": {"local_a": {"kind": "snooze", "until": NOW + H}}, "pinned": pinned}
            shown, _ = server.widget_visible(widget_status(main=[card("local_a", NOW - H)]), st, NOW)
            self.assertEqual([c["pinned"] for c in shown], [True] if "local_a" in scanner.pinned_ids(st) else [])


if __name__ == "__main__":
    unittest.main()
