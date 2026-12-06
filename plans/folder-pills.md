# Folder pills Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show a small folder-name pill above list rows, with same-folder rows in a section moved together under one pill.

**Architecture:** Page only. Two pure functions (`folderKey`, `groupByFolder`) sit in the part of `index.html`
that `tests/test_page_rule.py` already cuts out and runs in Node. `view()` regroups five section lists before it
builds `v.nav`, so arrow keys follow screen order. `listView()` puts a pill before the first row of each group.

**Tech Stack:** plain JS + inline CSS in `index.html`; Python 3.9 stdlib `unittest`; Node only as a test tool.

**Spec:** `plans/folder-pills-design.md` (approved 2026-12-02)

## Global Constraints

- One static `index.html`, inline CSS and plain JS, no build step. No scanner, `status.json` or server change.
- Tests must pass on both `python3` and `/usr/bin/python3` (3.9): `python3 -B -m unittest`.
- Never screenshot or read the text of the live page (port 8790). Visual checks use snapshots only
  (`python3 -I tools/snapshot.py`, served by `.claude/launch.json` "snapshots" on `127.0.0.1:8791`; reuse one tab).
- Made-up data only in fixtures; no real client names.
- No git commits unless the user asks (user's AGENTS.md).
- Group key = `repo` with a trailing ` (worktree)` removed and trimmed. Empty key: no pill, groups with nothing.
- Grouped sections: Needs you main rows, Working, Stale, Quieter, Caught up. Not scheduled rows, not Hidden.
- A group goes where its first (most urgent) row is; inside a group, rows keep their incoming order.
- Pill is `aria-hidden`, not clickable, never inside the selected-row highlight, shown in every view.

## Review Focus

1. A long folder name (e.g. 38 characters) at phone width: the pill truncates with an ellipsis, the row below is unchanged.
2. A worktree session and its main folder in one section: one pill, one group.
3. A card with no `repo` (missing, empty, non-string): no pill, stays at its own place, never joined to another empty one.
4. Arrow keys after regrouping move in on-screen order (because `v.nav` is built from the grouped lists).
5. Selected row and right-click menu: the pill sits outside `.row-wrap`, so the highlight and `placeCtx` placement are unchanged.

---

### Task 1: Grouping functions, wired into `view()`

**Files:**
- Modify: `index.html` (add functions after `applyState`, before `var loadSeq = 0;` near line 722; `view()` near line 778)
- Test: `tests/test_page_rule.py`

**Interfaces:**
- Produces: `folderKey(card) -> string` and `groupByFolder(cards: Array) -> Array` (a new array; input untouched).
  Both must be self-contained (no `str()` helper: the test harness only extracts `num` and `own` plus that region).

- [ ] **Step 1: Write the failing tests** in `PageRuleTests`:

```python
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
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -B -m unittest tests.test_page_rule -v`
Expected: the three new tests error with `ReferenceError: folderKey is not defined` / `groupByFolder is not defined`.

- [ ] **Step 3: Implement `folderKey` and `groupByFolder`** after `applyState` in `index.html`.
  `folderKey`: `''` unless `typeof card.repo === 'string'`; strip `/\s*\(worktree\)\s*$/`, trim.
  `groupByFolder`: one pass that collects buckets keyed by `folderKey` in first-seen order (an empty key makes
  its own one-card bucket), then flattens. Add a one-line comment saying what it's for.

- [ ] **Step 4: In `view()`, wrap** `v.needs`, `v.working`, `v.stale`, `v.quiet`, `v.caughtUp` in
  `groupByFolder(...)`; leave `v.sched` and `v.hidden` as they are. `v.nav` stays on the line after, unchanged.

- [ ] **Step 5: Run all tests on both Pythons**

Run: `python3 -B -m unittest` then `/usr/bin/python3 -B -m unittest`
Expected: `OK` on both (Node-based tests may be skipped on a Mac without Node; say so if they are).

### Task 2: The pill, its look, snapshots and notes

**Files:**
- Modify: `index.html` (CSS near `.row-wrap` line 228; `avatar()` line 1143; `listView()` lines 1323–1336)
- Modify: `tools/snapshot.py` (`WORKING`, line 115)
- Modify: `AGENTS.md` (new section "Folder pills (added 2026-12-02)")

**Interfaces:**
- Consumes: `folderKey(card)`, grouped lists from `view()` (Task 1).
- Produces: `avClass(card, items) -> string` (e.g. `'av-clay'`, `'av-stone'`), used by `avatar()` and the pill;
  `folderPill(card, items)` returning the pill node; `rowsWithPills(cards, items, kind, sel, firstSid) -> Array`
  of nodes (a pill before each row whose `folderKey` is non-empty and differs from the previous card's).

- [ ] **Step 1: Factor `avClass` out of `avatar()`** (the `m ? (m.soon ? 'stone' : m.av) : 'stone'` part, returned
  with the `av-` prefix). `avatar()` output must stay byte-for-byte the same.

- [ ] **Step 2: Add `folderPill` and `rowsWithPills`** next to `row()`. Pill markup:
  `div.fpill[aria-hidden=true] > span.fp-dot.<avClass> + span.fp-name` (text = `folderKey(card)`).
  In `listView()`, replace the `forEach(row …)` calls for `v.needs`, `v.working`, `v.stale`, `v.quiet`, `v.caughtUp`
  with `rowsWithPills(...)` pushed into `body`. Scheduled and hidden rows stay as they are.

- [ ] **Step 3: CSS** after `.row-wrap` rules: `.fpill` is an inline-flex pill, `align-self: flex-start`,
  height 22px, padding 0 10px, gap 6px, `margin: 8px 0 0 16px`, `border-radius: var(--r-pill)`,
  `background: var(--hover)`, `font: 500 12px/16px var(--font)`, `color: var(--ink-2)`,
  `max-width: calc(100% - 32px)`. `.fp-name` truncates (`overflow: hidden; text-overflow: ellipsis; white-space: nowrap`).
  `.fp-dot` is an 8px circle, `flex: none`.

- [ ] **Step 4: Snapshot data:** add a third card to `WORKING`: `sessionId` `local_example-92`, title
  `Made-up: tidy the import screen`, `repo` `internal-tools (worktree)`, `project` `tools`, `doing`
  `Renaming the import fields`, `lastActivityAgoMs` 60000, `startedAgoMs` 600000, matching `link`.
  It sits after `local_example-91`, so grouping must pull it up under `internal-tools`.

- [ ] **Step 5: Build snapshots and check them** (`python3 -I tools/snapshot.py`, then preview "snapshots" on 8791):
  - `normal` light and dark: Working shows `internal-tools` pill over two rows, then `client-a-bot` over one.
  - `snapshot-demo-light.html`: Needs you shows `pocket-shop-web` (demo-01, demo-05), `pocket-shop-ios`,
    `notes-app` (demo-03, demo-06), `my-blog`; the scheduled row has no pill.
  - Phone width (`resize_window` mobile): a long name ellipsizes; reset to desktop after.
  - Click a grouped row: the highlight covers the row only, not its pill. Arrow Down walks rows in screen order.
  - Console: no errors.

- [ ] **Step 6: Run all tests** on both Pythons: `python3 -B -m unittest` and `/usr/bin/python3 -B -m unittest`. Expected `OK`.

- [ ] **Step 7: Notes:** add the "Folder pills" section to `AGENTS.md` (when it applies: changing row order or
  list rendering; the key, the five grouped sections, that `groupByFolder` lives in the Node-tested region,
  the snapshot's third Working card). Keep it under 8 lines.
