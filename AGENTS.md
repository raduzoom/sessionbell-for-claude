# Sessionbell (folder: claude-sessions-needing-attention)

A local dashboard that shows which Claude desktop app (Code tab) sessions are waiting on the user, what
each one wants, and opens it in one click. macOS only, runs only on this Mac.

## Public name: Sessionbell (decided 2026-11-17)

When you write anything users or the public see (README, page title, PWA manifest, posts), the product is
**Sessionbell**, never "Claude Dashboard" or any name with "Claude" in it (Anthropic's trademark rules).
"Claude Code" may appear only to describe what it works with, with "Not affiliated with Anthropic" nearby.
Renamed on 2026-11-17: README, page and tab title, PWA manifest, banner title, server header, launchd labels.
Old plans, design files and the handoff keep the old name as history. The folder keeps its name (Dropbox
paths and session history point at it). Checks and reasons:
`marketing/naming.md`. Reddit launch: `marketing/reddit-plan.md`.

## Read first

- `handoff/handoff.html` (or its PDF): the behaviour, data contracts, security rules and pitfalls. It wins
  over everything else on behaviour.
- `plans/roadmap.md`: phases, global constraints, review focus, status.

## Rules

- Python 3 standard library only. The page is one static `index.html` (inline CSS + plain JS), no build step.
- Server port: **8790**, bound to `127.0.0.1` only.
- Never write to `~/Library/Application Support/Claude/`. The one thing the tool does to the Claude app is the
  reply bar typing a reply (below), which the user decided on 2026-11-12, setting aside the handoff's
  "the tool never changes the app".
- `status.json`, `state.json` and `logs/` hold real session titles: git-ignored, never uploaded, never
  screenshotted. Design work uses made-up data only.
- They all live in **`data/`**, which is marked ignored by Dropbox (`xattr -w com.dropbox.ignored 1 data`),
  so they stay on this Mac (decided 2026-11-12). Never mark single files: an atomic write drops the mark.
  If `data/` is missing, the scanner recreates and marks it; check with `xattr -p com.dropbox.ignored data`.
- `projects.json` stays at the top level and does sync: it holds project names and folders, no titles.
- Not a git repo (decided 2026-11-12). No git commands unless the user asks.

## Timers: `config.json` (added 2026-11-14)

When you change how fast the dashboard updates, edit `config.json` (top level, syncs, no titles), not the code:

- `scanEverySeconds` (5–120, default 10): the scanner agent's `--every` (see "Scanner runs as one process").
  Read by `install.sh` only, so re-run `./install.sh` after changing it.
- `pageRefreshSeconds` (2–300, default 5): how often the page re-reads the status. The server reads the file
  on every `GET /config.json` and serves only this key; the page asks once, so reload the page. No restart.
- `replyEnabled` (default `false`): turns the reply bar on (see "Reply bar"). Only `true` turns it on. The
  server reads it on every `POST /reply` and `GET /config.json`, so reload the page; no restart.
- `config.local.json` (top level, git-ignored, added 2026-11-17) overrides `config.json` key by key, read by
  the server (`read_config`) and `install.sh`. `config.json` is the published default; this Mac's own
  choices go in the local file. A broken local file is ignored, never turns replies on.
- A missing file or a wrong value falls back to the default. Worst-case delay is the two added together.
  Before 2026-11-14 they were fixed at 60 s and 30 s.

## Scanner (Phase 2)

    python3 scanner.py              # writes data/status.json; exit 1 when the status is an error
    python3 scanner.py --print      # grouped list with titles + folders with no rule: the user's terminal only
    python3 scanner.py --summary    # counts only: the only real-data output an agent may read
    python3 scanner.py --every 10   # keeps running, scanning every 10 s (what the login agent runs)
    python3 -B -m unittest          # tests (made-up data); also run with /usr/bin/python3 (3.9)

- Agents never run `--print` and never read `data/` or the app's session files beyond counts and field
  names. Real titles must not enter a chat.
- The scanner must run on Python 3.9 (`/usr/bin/python3`), standard library only.
- `--no-notify` skips banners; `--notify-test` sends one made-up banner and exits. Tests replace the
  banner sender, so no test ever shows a real banner.
- A turn in progress is "working" until 30 minutes of quiet, then "stuck" (changed from the handoff's 5).
- A finished turn whose background subagents still run is "working" too (asked/blocked still win). The session
  file can't show this; `subagent_activity` reads `~/.claude/projects/*/<cliSessionId>/subagents/agent-*.meta.json`
  (`finished: true` once done) and the matching `.jsonl`'s file time, never its text. An unfinished agent quiet
  for 30 minutes no longer counts (found 2026-11-13). Nor does one started over 72 hours ago (the meta file's
  time, `SUBAGENT_MAX_AGE_MS`): old transcripts from before the app wrote `finished` get their `.jsonl` file
  time bumped by other tools, which showed 39-day-old sessions as Working (found 2026-11-16). A subagent
  stopped with TaskStop (or Stop) never gets `finished: true`; its `.jsonl`'s last entry is a user message
  starting `[Request interrupted`, and `_was_stopped` skips it (only that prefix is compared). Before this, a
  finished turn that stopped its agents showed as Working for 30 minutes (found 2026-11-21).
- A Working card has a `doing` line (added 2026-11-13), shown bottom-left of its row: the plan step marked
  in progress, read from the last 1 MB of the CLI transcript by replaying `mcp__ccd_turn__update_plan` (and
  `TodoWrite`) calls; with no plan, the first line of your latest typed message. No model call: the text
  never leaves this Mac. Its time reads "for 27m", so "Working" shows only in the section header and badge.
  The plan list can sit 2 to 6 MB back (image reads fill the tail; later calls only say "advance"), which
  left the line as "In progress" (found 2026-11-15). So `transcript_doing` reads 1, then 4, then 16 MB
  (`DOING_TAILS`) until it holds a whole list; past the first step, lines over 50 KB are parsed only if
  they name a plan tool, which keeps it at a few ms.
- A btw session (`btwLoweredFrom` set) is never "blocked": the app's `postTurnSummary` can report the parent's
  blocked request, because the fork's transcript starts with the parent's history. It counts as review-ready,
  and its subtitle skips `needs_action` (found 2026-11-12; a change from the handoff's rule).
- Review (`review_ready`) lasts only until you open the session, like Unread: `classify` returns read once
  `lastFocusedAt` >= `lastActivityAt`, whatever `status_category` says (changed 2026-12-16, the user's ask; the
  handoff kept Review until the next turn). The app labels some turns review_ready that need nothing ("will
  report when it finishes"). A Haiku second opinion was considered and set aside: the app's label is already a
  model's, and only `lastFocusedAt` knows you've read it. Review and Unread share a rank (`RANK`, 3, in
  scanner and page, the user's call): Quieter is newest first whichever it is; `tests/test_page_rule.py`
  checks both tables match.
- The app no longer saves the next-step question (`turnWrapUp.needsUser` is in none of the session files,
  found 2026-11-12). For a finished turn with a `turnWrapUp`, the scanner reads the last 1 MB of the CLI
  transcript `~/.claude/projects/*/<cliSessionId>.jsonl`: the latest `mcp__ccd_turn__wrap_up` call's `ask`,
  unless a typed message came after it, makes the session "asked". Only `type: "assistant"` entries count
  (`api-request-blob` entries replay old messages). Transcripts hold real text: same rules as `data/`.

## Server and page (Phase 3)

    python3 server.py                   # http://127.0.0.1:8790 (loopback only)
    python3 -I tools/snapshot.py        # made-up snapshots in design/page-check/build/ (git-ignored)

- Demo GIFs and public screenshots use `snapshot-demo-light.html` / `-dark.html` (added 2026-11-15): invented
  sessions from `tools/demo-fixture.json`, with no client names. Clicks, Snooze, Dismiss and Send reply all work
  against fakes, and nothing touches the Claude app. Edit that file to change the story.
- Never screenshot or read the text of the live page. Live checks read only the tab-title count, console
  errors and HTTP headers. Design and contrast checks use the snapshots.
- Snapshots are served for the built-in browser by `.claude/launch.json` ("snapshots") on
  **`127.0.0.1:8791`**; it serves only `design/page-check/build/`. The browser pane has a tab limit: reuse
  one tab and `navigate` it.
- `index.html` holds the approved design's stylesheet inline (from `design/claude-design-result/sn.css`);
  edit it there. The project bar (top) and the Working section are later changes the canvas doesn't show.
- **Port `127.0.0.1:8793` is the widget's fake service** (added 2026-12-13): `tools/widget_fixture.py`, the real
  `server.py` on a throwaway copy with made-up data from `tests/fixtures/widget/`, replies off, no port option.
  Start it with `/usr/bin/python3 -I -B tools/widget_fixture.py`; `GET /probe` says what the demo widget sent
  (counts and made-up ids). Plan: `plans/notification-center-implementation.md`.
- **`GET /widget.json`** (added 2026-12-13) is the widget's list: the page's All-projects "Needs you" rows,
  then `workingRows` (the page's Working section) and up to three `finishedRows` (Quieter and Caught up as one
  list, newest first) for the places left free.
  When you change the order or hide rule, a section, a state or a `status.json` field it reads, change
  `server.widget_visible` / `_check_status` with the page and scanner (`tests/test_page_rule.py` compares
  them). It refuses anything it doesn't know, so a missed change shows as "unavailable", not a wrong count.
  Every save goes through `save_choices`, which makes older widget tokens stop working.
- **`POST /widget/action`** (added 2026-12-13) is the widget's only write: `{"action":"snooze"|"dismiss",
  "token":…}` with the page's own `Origin`. It saves only for a first-five row that is unchanged, unpinned and
  told apart from its twins (409 otherwise). It never pins, unpins, restores or replies. A running server has
  the route only after a restart.

## Notification Center widget (`macos/`, started 2026-12-13)

When you continue this work, or start it on another Mac, read `plans/notification-center-handoff.md` first
(state, setup checks, what the next phase must know).

Optional Swift app + WidgetKit extension; the dashboard never needs it. Plan:
`plans/notification-center-implementation.md` (run from the project root; its § Execution conventions has the
test, Demo build and Release commands). Build output stays in `~/Library/Developer/SessionbellBuild`.

- Debug and FixtureRelease are the demo (`local.sessionbell.demo`, port 8793); Release is real (8790).
- No signing identity on this Mac: targets are signed to run locally, and the widget works that way
  (checked 2026-12-13). Ignore chronod's "purging instead because we shouldn't cache it" log line.
- A second copy with the same bundle id confuses macOS, so the test run builds only the tests. After a
  Release build, `pluginkit -r <appex>` its widget unless it is meant to be installed, and check with
  `pluginkit -m -A -D -v -i local.sessionbell.demo.widget`.
- The real widget is installed only as `~/Applications/Sessionbell.app` (README § Notification Center widget).
  To update it: quit it, `trash` that copy, then follow the README's build, unregister and install commands.
- `project.pbxproj` uses explicit file lists: add every new file to its targets by hand.

## Running at login (Phase 4)

    ./install.sh             # both LaunchAgents, both always on (scanner: --every N); safe to re-run
    ./uninstall.sh           # stops both, moves the plists to the Trash; leaves data/ alone
    launchctl kickstart -k gui/$(id -u)/local.sessionbell.server    # restart after editing server.py
    launchctl print gui/$(id -u)/local.sessionbell.scanner           # state, runs, last exit code

- Labels `local.sessionbell.scanner` and `.server` (before 2026-11-17: `local.sessions-attention.*`; install.sh and uninstall.sh remove those), in `~/Library/LaunchAgents/`. Both run
  `/usr/bin/python3 -I` (3.9: launchd has a minimal PATH), so code must stay 3.9-compatible.
- A Mac set up before the rename may still run the old labels, so the restart line finds nothing: run
  `./install.sh` there once (done on MBR16 M4 on 2026-12-13).
- Logs: `data/logs/scanner.log` and `server.log` (Dropbox-ignored). They can hold real titles: agents check
  only their size or count lines, never read them.
- The page loads code fresh on reload, but the server keeps its Python code until restarted (the kickstart
  line above). Don't start a second `server.py` by hand on 8790: install.sh refuses to run while one holds it.
  The scanner needs no restart: it exits when `scanner.py` changes and launchd starts the new code.

## Scanner runs as one process (added 2026-12-19)

When you change how the scanner reads files, or its login agent: it is one long-running process
(`scanner.py --every N`, launchd `KeepAlive`), not a new process every N s (`StartInterval`, before 2026-12-19).
The user asked for it after the widget went in; measured on this Mac (Mac Studio, 98 session files):

- Before: each run parsed all session files, 55.7 MB, almost all `remoteMcpServersConfig`, which nothing reads:
  6.1 billion instructions, about 0.9 s of CPU on the efficiency cores and 250 MB peak, every 10 s.
- After: about 38 million instructions a scan when idle (about 160x less), about 75 million with sessions busy
  (about 80x less). About 18–27 MB resident; 64 MB peak once, at the first scan.
- `FileMemo` keeps what a scan worked out from a file and reuses it while the file's time, size and inode are
  unchanged; `prune()` ends a scan and forgets files no longer asked for. Each file is checked once a scan.
  Every reader takes an optional `memo`: without one (the one-shot `scanner.py`), nothing is remembered.
- Kept per file: session files (without `UNUSED_KEYS`), transcript ask and doing results, subagent meta and
  stop checks, folder listings of `~/.claude/projects` (`_index` replaces the per-session `glob`), and the
  status it wrote (the next scan's "previous", for banners).
- `_parse_session`: a changed session file usually keeps its own ~600 KB `remoteMcpServersConfig` bytes (26
  versions in 98 files), so its length and crc32 are remembered and an unchanged one is cut out unparsed
  (1.47 → 0.11 ms a file). A mismatch or anything odd falls back to a full parse.
- `attach_subagents` skips sessions idle for over 72 hours (`SUBAGENT_MAX_AGE_MS`): their subagents started
  no later than the session's last activity, so the age rule would ignore them anyway.
- `write_status` uses `json.dumps` (C encoder) instead of `json.dump` (pure Python): same bytes.
- A failing scan is logged by exception type and the loop goes on; launchd restarts the process if it dies.
- To measure: `/usr/bin/time -l` on a run, and compare "instructions retired". CPU time right after a sleep
  is inflated by the CPU waking up, so it overstates small scans.
- Snooze, Dismiss, Undo, Show again and Pin write `data/state.json` through `POST /state` (the server is its only
  writer). The page applies the same hide rule as the scanner (`hiddenBy` / `applyState`);
  `tests/test_page_rule.py` runs the page's code in Node against `scanner.hidden_by` (skipped without Node).
  Change both sides together.
- Snapshots get a fake state store (`window.__STATE_SINK__`); the `savefail` snapshot shows the failure toast.

## Caught up (added 2026-11-17)

A finished session you've read (nothing asked, not blocked, focused after its last activity)
used to vanish from the list. Now it goes to **Caught up**, a folded section between Quieter and Hidden, so it
can still be opened. The user chose the name (other options were Recent, Done, History).

- `status.json` `"caughtUp"`: cards with state `"read"`, unarchived and unpinned, last activity within
  `CAUGHT_UP_MS` (7 days), newest first, at most `CAUGHT_UP_MAX` (50). `counts.caughtUp` is its length.
  Never counted in Needs you, the badge or banners.
- Optional like `working`: the server's shape check and `listed_sessions` accept it (so a reply works from it).
- A read card's menu has Pin and Dismiss (no Snooze; Dismiss added 2026-11-18, the user's ask). A dismissed
  caught-up card goes to Hidden with `"section": "caughtUp"` until the session has new activity (or past the
  7 days); Show again or Undo puts it back. Scanner (`build_status`) and page (`applyState`) share the rule. Pinning moves it to the end of Quieter (as before); unpinning a read card
  sends it to Caught up. The page (`applyState`, `CAUGHT_UP_MS` / `CAUGHT_UP_MAX`) and the scanner share the
  rule; `tests/test_page_rule.py` checks it.
- Snapshots: `CAUGHT_UP` in `tools/snapshot.py`, added wherever the Working cards are.

## Mark read (added 2026-12-16)

The user asked for it on the right-click menu. **Mark read** (key R) is on Unread and Review cards (the Quieter
states, `MARKABLE`), pinned or not; never on Needs you, Working or read cards. It saves
`state.json` `"read": {sessionId: {"lastActivityAt", "at"}}` through `POST /state` `action: "read"`, and the
session then counts as read until its `lastActivityAt` moves: Caught up, or the end of Quieter when pinned.
Opening a Review session in the app doesn't clear Review, because the state comes from the app's summary,
not focus. Before this, a Review card stayed in Quieter until you dismissed it.

- It keeps the pin and any hide entry. The toast's Undo sends `action: "unread"` (`showToast`'s `undoAction`), not
  `restore`, so Show again on a hidden card never clears a read mark.
- The rule is in three places: `scanner.marked_read` (right after `classify`), the page's `markedRead`
  (in `applyState`), and `server.marked_read` (in `widget_lists`). `tests/test_page_rule.py` compares them,
  and the widget cases include read marks. `prune` drops marks older than 90 days and keeps the newest 1,000.
- The widget's `_check_state` refuses a broken `"read"` (unavailable), the same as for other entries.
  Snapshots: `snStateSink` in `tools/snapshot.py` handles `read` / `unread`.

## Master sessions are ignored (added 2026-12-16)

The user's call: a session whose title contains "master session" (`scanner.MASTER_TITLE`, any case, whole
words) runs a project through child sessions and only repeats what they ask, so `build_status` leaves it out
like an archived one: no section, count, banner, widget row or reply. Its folder stays in the New session
picker. The title is the only sign: of 3 master titles on 2026-12-16 only one was a `spawnedFrom.sessionId`
parent, and 3 ordinary sessions that started one side task were parents too. Page and widget need no change,
since they only see `status.json`. To show one again, rename it.

## Dismissing a Working card (added 2026-11-21)

The user's manual override for a session that only looks busy. Dismiss on a Working card hides it (Hidden,
`"section": "working"`) until the session's `lastActivityAt` moves, the same rule as every dismiss; a pin
wins. Scanner (`build_status`) and page (`applyState`) share it; `tests/test_page_rule.py` checks it. A
session that really runs moves `lastActivityAt` often, so it comes back on its next activity.

## Folder pills (added 2026-12-02)

When you change row order or how list sections render: a small pill with the folder name (`repo`, worktree
suffix dropped: `folderKey`) sits above each group of same-folder rows. In Needs you (main rows), Working, Stale,
Quieter and Caught up, `view()` moves same-folder rows together (`groupByFolder`): the group goes where its first
row was, order inside kept, so `v.nav` (arrow keys) follows the screen. Scheduled and Hidden rows aren't grouped.
A group is project + folder name (`groupKey`), so two projects' `website` folders stay apart. In Quieter, read
(pinned) cards stay last, grouped among themselves (`groupQuiet`), to keep the Pinned rule. A row with no pill
right after a group (a scheduled row, or no folder) gets a gap (`pillMarks` → `.after-group`).
Pill colour (added 2026-12-02, the user's ask): each project's `"color"` in `projects.json`, one of `clay`,
`lavender`, `teal`, `sand`, `rose`, `slate`, `sage` (`PILL_COLORS` / `pillColor`; anything else is slate). The
scanner passes it through untouched. Tokens `--pc-<name>-bg/-ink` for light and dark sit next to `--av-*`: muted,
away from the Asked/Stuck/Blocked hues, text 6.4:1 or more. To add a colour, add it in all three places (and to
`PILL_COLORS` in `tools/snapshot.py`, which colours the design fixtures' projects in turn).
The project bar's pills use the same colour (`pillButton`'s `tint`, `.pill.tint` / `.tint-<name>`): tinted when
not selected, the colour's ink as fill when selected. "All", coming-soon and sub-project pills stay neutral.
Page only: the scanner and `status.json` order are unchanged. Both functions sit in the Node-tested part of
`index.html` (`tests/test_page_rule.py`). The pill is `aria-hidden`, outside `.row-wrap`. Design:
`plans/folder-pills-design.md`. Snapshots: a third Working card (`internal-tools (worktree)`) shows a group of two.
Right-clicking a pill (added 2026-12-03, the user's ask) opens a menu with **New session in <folder>**: the same
`claude://code/new?folder=` link as the New session picker, placed like a row's right-click menu (`openCtx` /
`placeCtx`; `S.menu` is `fctx:<first row's sessionId>`, so each pill has its own; Escape goes back to that row).
The page finds the folder in `status.json` `"folders"` by the row's project and folder name (`folderOf`,
Node-tested; most recently used wins a same-name tie); a folder the scanner didn't list (missing, temporary)
gets no menu. A visible + button on the pill came first the same day and was removed at the user's ask.

## Pinned (added 2026-11-15)

A pinned session keeps its place: same section, same order (within its folder group: see Folder pills), with a pin in a ringed circle before its title
(and "Pinned" in the session pane). It never gets its own section (the user's call, 2026-11-15). Once you've
read it, when it would drop off the list, it stays at the end of Quieter with a grey "Read" badge until you
unpin it. Pin / Unpin is the first item in the "More actions" menu; a pinned card's menu has only Unpin (plus
Mark read on an Unread or Review card), a working card's Pin and Dismiss. Right-clicking a list row opens the same menu at the pointer in every layout (added
2026-11-16: `openCtx` / `placeCtx` in `index.html`, kept inside the list).
While any of these menus is open, **P** runs Pin / Unpin and **D** runs Dismiss (added 2026-11-21, the user's
ask); **R** runs Mark read (2026-12-16). Each item shows its letter on the right (`keyHint`, `menuKeys`). A menu
without that item ignores the key.

- `state.json` has `"pinned": {sessionId: {"at": ms}}`, written by `POST /state` with `action` `pin` / `unpin`.
  Pins never expire; the server keeps the newest 200 (`MAX_PINS`). The latest choice wins: pinning clears a
  snooze or dismissal, and snoozing or dismissing unpins. Restore never touches a pin.
- In `status.json` a pinned card has `"pinned": true`; a read one has state `"read"` and sits in `quiet`.
  A pin beats any hide entry. Counts and banners are unchanged by pinning (`counts.pinned` is just a count).
- Page and scanner share the rule (`isPinned` / `pinned_ids`; `applyState` drops a `read` card once
  unpinned); `tests/test_page_rule.py` checks it. Snapshot `pinned` pins one Needs-you card and adds a read one.
- Archived sessions lose their place; their pin stays in `state.json` until it falls past the 200.

## New session (added 2026-11-16)

The header's **New session** button (outlined, so Send reply stays the one filled button) opens a picker:
a search box, then folders grouped by project (the project you're viewing first), then "Another folder".
A folder row is a plain link, `claude://code/new?folder=<URL-encoded absolute path>`: the Claude app opens
its Code tab on a new session with that folder chosen, and you write the first message there. "Another
folder" is `claude://code/new` with no folder. The app also reads `q=` (a first prompt); we don't send one.

- Found 2026-11-16 in the app's link handler (`app.asar`, host `code`, path `/new`, params `folder`, `q` or
  `prompt`, `file`). It's undocumented: if the app changes it, rows will open the app but not the folder.
- The scanner writes `status.json` `"folders"` (`folder_list`): every folder a session ran in, archived ones
  too, worktrees cut back to the repo, newest use first, then the `projects.json` rule folders never used
  (`lastUsedAt: null`). Missing folders and `/tmp/`, `/private/`, `/var/folders/` are left out; at most 200.
  `path` shows the home folder as `~`. Folder paths are private data like titles: same rules as `data/`.
- `folders` is optional: the server doesn't check it, and the page drops entries that aren't absolute paths
  (`goodFolder`), so a bad list only empties the picker. Snapshots make up folders from their own cards
  (`with_folders` in `tools/snapshot.py`).
- The click is a real link; the picker closes 50 ms later, because a link removed from the page doesn't open.

## Finder Quick Action (added 2026-11-26)

`tools/quick_action.py` writes `~/Library/Services/Open in Claude Code.workflow` (an Automator Run Shell Script
service for Finder, built with plistlib) and runs `pbs -update`; `--remove` trashes it, `--dry-run <dir>`
only writes it. Same `claude://code/new?folder=` link as the New session picker. Files map to their folder,
duplicates drop, at most 5 sessions (`MAX_FOLDERS`), a second apart. Optional: not part of `install.sh`.

- The Claude app installs its own `Claude - codeHere.workflow` ("New Claude Code Session Here"), but it only
  takes the first folder and wasn't showing in the user's Quick Actions menu (found 2026-11-26). Ours is
  separate and takes files too.
- `tests/test_quick_action.py` runs the script with fake `open` and `sleep`: no test opens the app.
- zsh gotcha: `typeset -U dirs` makes a scalar, so the array started with an empty entry; it's `typeset -aU`.

## Reply bar (added 2026-11-12)

The session pane's footer is a reply box (Enter sends, Shift+Enter adds a line); Open session and a "More
actions" menu (Snooze, Dismiss) sit in its header. Plan: `plans/reply-bar.md`.

- **Off by default** (decided 2026-11-15, before sharing the tool): it types into another app with
  Accessibility permissions, so a new user must opt in with `"replyEnabled": true` in `config.json`. While
  it's off the pane has no footer, Open session is the filled button, and `POST /reply` answers 403 before
  doing anything. `config.json` keeps it `false` (the published default); this Mac turns it on in
  `config.local.json` (the user's choice, 2026-11-15; moved there 2026-11-17). Snapshot
  `replyoff` shows the off state, the others show it on.
- `POST /reply {"sessionId", "text"}` has the same guards as `POST /state` (Host, Origin, JSON), a 64 KB body,
  1–4,000 characters, and only goes to a session in the current `data/status.json`. One send at a time (409).
- The Claude app has no API for this. `type_into_claude` in `server.py` opens the `claude://` link, waits
  until that session's `lastFocusedAt` moves on (the only field it reads), then runs `TYPE_SCRIPT` through
  `osascript`, with the text as argv, never inside the script. The script types only when Claude is
  frontmost and the focused element is an `AXTextArea`. It pastes and presses Return, puts the whole
  clipboard back (the reply is marked transient), then brings back the app that was in front.
- It needs macOS permissions for whatever runs the server (the login agent runs `/usr/bin/python3`):
  **Device Control and Data Access** (this macOS's name for Accessibility) and Automation for System Events.
  When a permission is missing, the page shows how to fix it; the reply bar's ⓘ tooltip says so too.
- Claude is an Electron app: macOS can't see its message box until a client sets `AXManualAccessibility`
  on it (without that, `AXFocusedUIElement` fails: found 2026-11-13), and then takes about 2.5 s to show
  it. So the server turns it on (`PREPARE_SCRIPT`) before opening the session, the typing script waits up to
  6 s for the focused `AXTextArea`, and the setting is put back afterwards, also when a send stops early.
- Tests replace `httpd.reply_sender`, and `SenderTests` replace `subprocess.run`: no test ever opens a
  session or types into the app. Agents never send a real reply; the user does the first real send.
- Snapshots get a fake `reply` in `window.__STATE_SINK__`; in `savefail` it fails, to show the error under the box.

## Installed app (PWA, added 2026-11-12)

    python3 -I tools/make_icons.py      # redraws pwa/icon*.png, apple-touch-icon.png, icon.svg (stdlib, ~10 s)

- `pwa/` holds the manifest, `sw.js` and icons. `server.py` serves only the files listed in `STATIC`; add a
  file there and in `tests/test_pwa.py`, or it 404s. CSP has `manifest-src 'self'; worker-src 'self'`.
- `sw.js` caches only the page shell (`/`, which holds no session data), network first, so the app window
  opens while the server is down and shows the red "Can't reach" banner. It must never cache or answer
  `/status.json` or `/state.json` (real titles); `tests/test_pwa.py` checks this. Bump `CACHE` when you change
  its caching.
- The page sets the Dock badge to the tab-title count (a dot for "(!)") and keeps `theme-color` in step
  with the theme. Snapshots (`window.__STATUS_SOURCE__`) never register the worker or touch the badge.
- Install: Chrome at `http://127.0.0.1:8790` → Install icon in the address bar (or ⋮ → Cast, save and
  share → Install page as app); Safari → File → Add to Dock. The app is per origin: install from
  `127.0.0.1`, not `localhost`. The server must run (login agent, Phase 4) for live data.
- PWA checks run on made-up data: `python3 -I tools/snapshot.py` writes `design/page-check/build/pwa-root/`,
  and `.claude/launch.json` "pwa-check" runs the real `server.py` on it at **`127.0.0.1:8792`**. Stopping that
  preview and reloading tests the offline start.

## Handoff PDF

When you change `handoff/handoff.html`, rebuild the PDF (needs `uv`, from Homebrew; uses installed Chrome):

    uv run --with playwright==1.63.0 python handoff/build_pdf.py --pdf-only

- Without `--pdf-only` it also retakes the 5 screenshots (made-up data, through `tools/snapshot.py`'s
  `build()`); run that when the page's look changes. `--pdf-only` reuses `handoff/build/screenshots/`.

## Design handoff (Phase 1)

When you change anything in `design/claude-design-handoff/`, rebuild and check the zip:

    python3 -I design/claude-design-handoff/make_handoff.py

It fails if a real client name, a phone number or a non-`TICKET-` ticket key is in the package. The
forbidden-name list lives only in that script, which is not part of the zip.
