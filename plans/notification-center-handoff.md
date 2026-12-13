# Notification Center widget: handoff to another Mac

Written 2026-12-13, after Phase 2. Read this first, then the plan and the design.

- Plan (tasks, contracts, commands): [notification-center-implementation.md](./notification-center-implementation.md)
- Design (behavior, phase records): [notification-center-widget.md](./notification-center-widget.md)
- Layout: [notification-center-layouts.png](./notification-center-layouts.png), option B on the right
- Project rules: [AGENTS.md](../AGENTS.md). Not [handoff/handoff.html](../handoff/handoff.html), which is the dashboard's spec.

## Where it stands

| Phase | Tasks | State |
| --- | --- | --- |
| 1 · Native path | 1–2 | Done. Checkpoint 1 passed: the user checked the demo widget on the first Mac. |
| 2 · Server summary | 3–4 | Done. |
| 3 · Usable list | 5–7 | Done. Checkpoint 3 passed (2026-12-13, second Mac): see the design's Phase 3 record. |
| 4 · Actions | 8–9 | Done. Checkpoint 4 passed (2026-12-13, second Mac): see the design's Phase 4 record. The running dashboard server needs a restart to get the new route (Phase 5). |
| 5 · Acceptance, install, rollback | 10 | Installed on the second Mac (2026-12-13). Checkpoint 5 passed (2026-12-13). Automatic refresh and sleep and wake are still unobserved: see the design's Phase 5 record. |

Last results (first Mac): 295 Python tests OK on 3.14.7 and on `/usr/bin/python3` 3.9.6, none skipped. Node 26.7.0. Mac tests 1/1. Demo and Release builds succeeded. macOS 27.2.1, Xcode 27.2.

**Nothing is committed.** All the work is uncommitted files on `main`, delivered to other Macs by Dropbox. No branch, commits or pushes (plan § Global Constraints) unless the user asks.

## Start on the new Mac

The widget needs macOS 27.0 or newer and Xcode 27. No signing identity is needed: the targets are signed to run locally.

1. Let Dropbox finish syncing. Close the sessions for this project on the old Mac, so the two don't edit the same files.
2. Open the project. It uses git-sync (`.git` is a pointer file); the sync-on-open task builds this Mac's git data. It never changes working files. Never use VS Code's Pull or Sync Changes here.
3. From the project folder (adjust the path if Dropbox lives elsewhere):

```bash
cd ~/Dropbox/hosts/devsite/projects/claude-sessions-needing-attention
```

4. Check that every file arrived. All lines should say OK. This is only true before new work starts.

```bash
shasum -a 256 -c plans/notification-center-handoff.sha256
```

5. Check the tools. Node is needed: without it the page comparison is skipped, and a skipped test doesn't count.

```bash
sw_vers -productVersion && xcodebuild -version && node --version && python3 --version && /usr/bin/python3 --version
```

6. Run the tests. Expect `Ran 295 tests` and `OK` with nothing skipped, both times.

```bash
python3 -B -m unittest
```

```bash
/usr/bin/python3 -B -m unittest
```

7. Run the Mac tests (1 test), then the demo build.

```bash
xcodebuild -project macos/Sessionbell.xcodeproj -scheme Sessionbell -configuration Debug -destination 'platform=macOS' -derivedDataPath "$HOME/Library/Developer/SessionbellBuild" test
```

```bash
xcodebuild -project macos/Sessionbell.xcodeproj -scheme Sessionbell -configuration FixtureRelease -destination 'platform=macOS' -derivedDataPath "$HOME/Library/Developer/SessionbellBuild" build
```

8. Widget registration is per Mac. Open the demo app, then look for "Sessionbell Demo" in Edit Widgets.

```bash
open "$HOME/Library/Developer/SessionbellBuild/Build/Products/FixtureRelease/Sessionbell.app"
```

9. In Claude Code you need the superpowers plugin and the shared Playwright browser (`~/Dropbox/Configs/claude/.claude/guides/playwright-browser.md`). If either is missing, run the machine migration (`~/Dropbox/Configs/machine-migration/`).

## Prompt for the new session

```text
Continue the Sessionbell Notification Center widget. Read plans/notification-center-handoff.md first, then the plan and design it links. Restore the progress ledger from the handoff's appendix. Start Phase 3 (Tasks 5–7) with superpowers:executing-plans, test first, and stop at Checkpoint 3. No branch, commits or pushes. Check this Mac with the handoff's "Start on the new Mac" steps before changing anything.
```

## What Phase 3 must know

The tasks are written in the plan. These came out of Phases 1 and 2 and are easy to miss:

- **Don't reuse `ProbeClient`** (Tasks 5 and 9). The Phase 1 probe ignores the POST status, hardcodes Origin, follows redirects and has no size limit. It and its view are temporary.
- **Proxies** (Task 5): set the session's `connectionProxyDictionary` so requests can't go through a proxy.
- **Test resources** (Task 5): `SessionbellTests` needs a Resources build phase to bundle `summary.json`.
- **The Xcode project is edited by hand.** It uses explicit file lists, so add every new file to its targets. The script that first generated it was temporary and is gone.
- **Lookalike titles** (Task 6) must be compared as the server does: remove format characters (Unicode category Cf), collapse whitespace, take the first 24 code points, ignore case (`widget_rows` in [server.py](../server.py)). Titles keep those characters on the wire.
- **Equal folder labels are ambiguous** (Task 6). Labels are cut at 24 characters, and a worktree suffix is dropped, so two rows can get the same label. Route their actions to the dashboard.
- **Actions** (Task 8, later): read saved choices with the strict reader (`widget_inputs`), never `read_state`, and compare tokens with `hmac.compare_digest`.

## How things behave

- `GET /widget.json` returns the page's All-projects "Needs you" rows: `schema`, `generatedAt`, `total`, `working`, up to five `rows`. Errors are 503 with `{"error":"late"}` (scan older than 180 s) or `{"error":"unavailable"}`. Tokens change on every saved choice and every server restart.
- The fake service is `/usr/bin/python3 -I -B tools/widget_fixture.py` on `127.0.0.1:8793`: the real server on a temporary copy with made-up data. Every read counts as a new scan. `GET /probe` reports what the demo widget sent, so no screenshot is needed. Its `POST /widget/action` is a stand-in until Task 8.
- Debug and FixtureRelease are the demo (`local.sessionbell.demo`, port 8793). Release is real (port 8790).
- A second copy of an app with the same bundle id confuses macOS. After a Release build, unregister its widget with `pluginkit -r` unless you mean to install it.
- The chronod log line "purging instead because we shouldn't cache it" is a false alarm.
- Privacy: agents never read `data/`, session files or transcripts, never screenshot the live dashboard or widget, and check live things by counts or HTTP status only.

## Left behind on the first Mac

| What | What to do |
| --- | --- |
| `.superpowers/` (progress ledger) is marked ignored by Dropbox | Recreate it from the appendix. |
| Backup of `server.py` from before the widget, in `~/Library/SessionbellRollback.*` | Copied to [notification-center-server-before.py](./notification-center-server-before.py) for Task 10's rollback. |
| `data/` (real scan and saved choices) | Nothing. Each Mac has its own; tests don't use it. |
| Build output, demo widget registration | Rebuild (steps 7 and 8). |
| Login agents for the dashboard | Only needed for the real widget (Phase 5). Check with `launchctl print gui/$(id -u)/local.sessionbell.server`; install with `./install.sh`. |

Before Phase 5:

- **Which Mac gets the real widget** is the user's choice. Phase 5 installs on the Mac you're working on.
- **The first Mac's dashboard server** still runs the code from before Phase 2. It loads the new code at its next restart or reboot.
- **`config.local.json` syncs through Dropbox**, and it has `replyEnabled: true`. A dashboard installed on the new Mac therefore has the reply bar on (it still needs that Mac's Accessibility and Automation permissions).

## Appendix: progress ledger

Save the block below as `.superpowers/sdd/notification-center-implementation/progress.md`, put a `.gitignore` containing `*` in `.superpowers/sdd/`, and mark the folder ignored: `xattr -w com.dropbox.ignored 1 .superpowers`.

```text
# SDD ledger — plan: plans/notification-center-implementation.md
Ruling: no branch, no commits, no task-start/task-done scripts (they need git) — plan "No Git commands" and CLAUDE.md "Always" win over the skill — cost: no per-task BASE ranges; review reads the new files.
Ruling: execution stops at Checkpoint 1 (end of Task 2) — the plan's "Stop at each phase checkpoint" — cost: later phases wait for a yes.
Note: one read-only `git log`/`git status` ran before the plan was read.
Baseline 2026-12-13: python3 3.14.7 280 OK; /usr/bin/python3 3.9.6 280 OK; node 26.7.0; Xcode 27.2 (plan saw 27.0); macOS 27.2.1; 0 codesigning identities; 8793 free.
Rollback copy of server.py: plans/notification-center-server-before.py
Pre-flight: Task1→Task2 shared: fixture GET /widget.json + POST /widget/action (Task 4/8 shapes) consumed by the probe widget. Fixture POST needs Origin http://127.0.0.1:8793; probe sends exactly that. No conflict.
Task 1: complete — tests.test_widget_fixture RED (no tools/widget_fixture.py) → OK on 3.14 and 3.9; live: two reads, generatedAt advanced, 6/2/5, loopback only, no 8790 socket, second start refused.
Ruling: fixture adds GET /probe (read count, rejected count, made-up ids acted on) — request logs are off and the agent may not screenshot Notification Center, so there is no other evidence of the widget GET/POST — cost: one extra fixture-only route.
Ruling: CODE_SIGN_INJECT_BASE_ENTITLEMENTS = NO for FixtureRelease and Release — ad-hoc builds otherwise carry get-task-allow — cost: no debugger on those builds.
Ruling: scheme builds only the tests for testing (app buildForTesting=NO) — review finding: the Debug run registered a second demo widget — cost: app compile errors show at Demo build, not Mac tests.
Final: fixed duplicate widget copy from Mac tests — observed 2 registrations before; after: test run leaves no Debug .app, 1 registration; Mac tests 1/1, Python 281 OK on 3.14 and 3.9.
Final: minor (deferred): no test compares Info.plist/bundle ids/scheme with Environment.swift, or checks Release (Task 10 checks Release by hand).
Final: minor (deferred): probe ignores POST status, hardcodes Origin, no redirect refusal or size limit — Tasks 5 and 9 must not reuse ProbeClient.
Final: minor (deferred): SessionbellTests needs a Resources phase when Task 5 bundles summary.json.
Final: Ruling: proxy setting (connectionProxyDictionary), cold-launch URL delivery, stale-token risk, rendering — left to Tasks 5, 7, 4/8, 6 as planned — cost: none in Phase 1, the probe only talks to loopback with made-up data.
Task 2: complete — user confirmed gallery, links, buttons, refresh, app quit; /probe reads 8, 3 actions, 0 rejected. Checkpoint 1 PASSED 2026-12-13. Lesson saved in general-app-knowledge/docs/macos-widgets.md.
Checkpoint 1 → user: "Yes, start Phase 2".
Task 3: complete — ProjectionTests + PageRuleTests widget parity RED (no widget_inputs) → 4/4 on 3.14 and 3.9; three deliberate ordering breaks each fail parity (22, 103, 44 subtests).
Task 4: complete — SummaryTests + test_widget_revision RED (404, no widget_rows/revision, address in log) → 11 pass; fixture tests RED (no fixture.server) → 2 pass; full suite 294 OK on 3.14 and 3.9, no skips; server.py --help under -I OK.
Live on 8793 (made-up): dashboard in shared Playwright browser and /widget.json agree before and after restore+pin (6/2 → 7/2, same first five), 0 console errors/warnings; tab closed, fixture stopped, temp root removed.
Ruling: state.json with "version" other than 1 or no "hidden" object is unavailable; hidden cards with an unknown section are unavailable (the page would treat them as main) — plan "reject malformed relevant sections" — cost: widget says unavailable where page still lists.
Ruling: a scan time or activity later than the server clock is refused with no tolerance — plan "future scan or activity" — cost: a scan finishing between the clock read and file read would show unavailable once.
Ruling: GET /widget.json turns any unexpected exception into 503 unavailable and logs only the exception type — plan "no raw error strings" — cost: less to debug from the log.
Ruling: the fixture's stand-in POST lives in tools/widget_fixture.py's handler subclass; production server has no /widget/action until Task 8.
Final: fixed invisible characters defeating lookalikes (and a blank-looking title) — test_invisible_characters_dont_hide_lookalikes RED (6 failures)→GREEN, suite 295/295 on 3.14 and 3.9. Task 6 must compare titles with format characters (Cf) removed.
Final: minor (deferred): folder labels that differ only after 24 characters come out identical; Task 6 must treat equal labels as ambiguous.
Final: Ruling: POST /state still reads a broken state.json forgivingly and rewrites it (predates this phase; plan keeps it). Task 8 widget_action must use the strict reader — cost: a dashboard click over a corrupt file drops pins and hidden choices, as today.
Final: Ruling: duplicate session ids are refused (files are per account/org folder) — cost: widget unavailable if the app ever leaves one session in two accounts, while the page lists both.
Final: Ruling: folder grouping whitespace oddities, a second server on the same root, the fixture's == token compare — left — cost: none in normal use.
Note: the strict reader accepts the first Mac's real scan (counts only): need-you 1 = counts.main 1, working 2, on both Pythons.
Phase 2 done; waiting at Checkpoint 2.
```
