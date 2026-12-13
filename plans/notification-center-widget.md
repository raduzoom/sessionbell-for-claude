# Sessionbell in macOS Notification Center

**Design and phased roadmap · Approved 12 December 2026**

The user chose interactive option C and layout B, then approved this design and roadmap. On 2026-12-13 they asked for the [detailed implementation plan](./notification-center-implementation.md) to be implemented. Phases 1–5 are built: see their records below.

## What success looks like

Open Notification Center, see which sessions need attention across all projects, then open one or put it aside without searching the dashboard. The most useful early milestone is a working list with reliable links and refresh. Add actions that change state only after that list can be trusted.

**Layout B** is the right-hand mockup in [the comparison](./notification-center-layouts.png). The sample data below is invented.

```text
Sessionbell                         ↻
6 need you · 2 working
─────────────────────────────────────
Website redesign                 ◷  ×
Asked · waiting 8m
Weekly digest                    ◷  ×
Asked · waiting 25m
Database migration               ◷  ×
Stuck · waiting 42m
Export pipeline                  ◷  ×
Blocked · waiting 1h
Checkout polish                  ◷  ×
Blocked · waiting 3h
─────────────────────────────────────
Scanned 2m ago           Open all (6) ↗
```

| Control | Result |
| --- | --- |
| Title or status line | Open that session directly in the desktop app. Opening alone never hides it. |
| Clock | Snooze for one hour from the click. The dashboard retains its other durations. |
| × | Dismiss until new activity. The session remains recoverable through Hidden → Show again on the dashboard. |
| Refresh | Fetch the latest completed scan and current saved choices. Never launch a scan or send a notification. |
| Header or Open all | Open the local dashboard with All projects selected. Show the total even when only five fit. |

Use one **large** native widget initially. Target five rows at standard size. Keep the time, status and separate click targets legible if macOS gives less space. Truncate long titles first, then show fewer whole rows if necessary. Keep the full count. Show a pin in place of both actions on pinned rows. Unpinning stays on the dashboard. Keep the title, state text, icon and waiting time. Omit questions, routine folder labels, excerpts, reply controls, project filters and other sections. No new menu bar item, banner system, always-running helper or distribution work.

Reuse Sessionbell's typography and status cues from `index.html`. Use native materials and system colors in light, dark and tinted appearances. Give each icon an accessible action name with the session context, a tooltip where supported and a distinct hit area. Test with VoiceOver and Increase Contrast. Preserve the text when tint removes color. Target contrast of 4.5:1 for normal text and 3:1 for icons and large type. Aim for 28–32 pt controls on Mac.

## Approaches

1. **Selected — WidgetKit reads the local server.** A small Swift macOS app embeds a SwiftUI WidgetKit extension and routes clicks. The extension requests a limited list from the running Python server. App Intents perform actions. This keeps the current scanner and state writer and avoids access to private folders. It depends on the server for data and on macOS for automatic updates.
2. **Alternative — a resident companion tracks changes.** A running app could request timeline reloads on important changes and exchange a limited snapshot through an App Group. It adds login, signing, data retention and lifecycle work. It still cannot guarantee immediate refresh. Reconsider only if measured delays make the first approach inadequate.

The large widget uses [Apple's widget links and host app](https://developer.apple.com/documentation/widgetkit/creating-a-widget-extension), [interactive buttons](https://developer.apple.com/documentation/widgetkit/adding-interactivity-to-widgets-and-live-activities) and [short network requests](https://developer.apple.com/documentation/widgetkit/making-network-requests-in-a-widget-extension). The dashboard remains usable on its own with no Xcode requirement.

## Approved behavior

- **Ordering.** Use the all-projects Needs you list. Apply current saved choices first, group the main rows by folder in the same order as the page, then append scheduled rows. Take up to five. Count all visible main and scheduled rows exactly once. Working gets its own count. Stale sessions, Quieter, Caught up and Hidden never inflate either total. Do not copy the screenshot or any real titles into test data.
- **Lookalikes.** Invisible characters (zero-width spaces, soft hyphens, direction marks) don't count as a difference. If two rows would display the same title, including after truncation, show the short folder name on their second line in place of waiting time. Keep status text and put the time in the accessibility label. Never use a full path. Where the folder is missing or still leaves the rows indistinguishable, replace both actions with a dashboard link so the user can check the details first. Keep each title link bound to its own session. This is the only exception to the title-only layout.
- **Privacy.** Choosing the widget makes session titles visible wherever it is placed, including the desktop if added there. Mark titles and any short folder labels privacy-sensitive, honor system redaction and use invented gallery previews. macOS controls rendered snapshots. Do not promise that redaction covers screen sharing. Keep questions off the widget.
- **Freshness.** Always identify when the scanner produced the data, using dynamic relative time. The dashboard's normal scan interval is 10 seconds. [WidgetKit budgets automatic updates](https://developer.apple.com/documentation/widgetkit/keeping-a-widget-up-to-date/). Request the next update in about five minutes, and request a reload on host launch and explicit refresh. Measure actual intervals outside the debugger. No promise of live updates.
- **Two different delays.** If the server receives a request and its scan is over three minutes old, label the scan late and suppress counts and row controls. If a valid widget snapshot simply ages, keep the scan time visible and schedule a second timeline entry at about five minutes from display reading “Older snapshot · Refresh”. Hide stale actions and replace any zero with “Refresh to check”. Delay of that entry is possible. Only a fresh response can diagnose the scanner. Always recheck actions on the server.
- **Recovery.** With a fresh, valid empty result show “Nothing needs you right now” with the scan time. Missing or malformed data, incompatible schema, server failure or timeout gets a short unavailable message, Refresh and Open all. Never infer zero. Never silently queue actions offline. On an uncertain save say “Couldn’t confirm. Refresh to check.” A rejected stale action says “Session changed. Refresh.” Recovery must work with the host app closed.

- **Working rows** (added 2026-12-13, the user's ask after using the real widget). Working sessions fill the places the "Needs you" rows leave free, five rows in all, in the page's Working order. Each shows its title and "Working", opens its session, and has no buttons. With five or more needing you, none show. Sent as `workingRows` (`openId`, `sessionId`, `title`), nothing else about them.

- **Finished rows** (added 2026-12-13, the user's ask). In the places still free after that, at most three finished sessions: the dashboard's Quieter and Caught up as one list, newest first, with the saved choices applied. Title and "Finished", opens the session, no buttons. Sent as `finishedRows`, the same three fields. Stale sessions never show.

- **Section headings** (added 2026-12-13, the user's ask). A small uppercase heading, "Needs you", "Working" or "Finished", over each section that has a row. The headings come out of the rows' height; five rows and three headings fit the large widget.

- **Pins** (added 2026-12-13, the user's ask). Working and finished rows carry `pinned` and show the pin mark. Pinned finished sessions come before the others, so they can fill all three finished places. Stale sessions don't show, pinned or not.

## Data flow and action safety

```text
existing scanner → local status ─┐
                                 ├→ server.py → widget summary → WidgetKit
current saved choices ───────────┘       ↑                       │
                                  checked action ← App Intent ───┘
row link → host app → validate against fresh summary → desktop session
```

Widget contracts are internal to this Mac. Keep the current scan and state formats, PWA, two LaunchAgents, banners and browser routes intact. The optional native targets are the only extension to the existing Python and static-page stack. This design extends the handoff's browser-only initiation of Snooze and Dismiss. The server remains the only writer.

**Read.** Add `GET /widget.json` on the existing server. A healthy v1 response contains only `schema`, `generatedAt` (epoch milliseconds), `total`, `working`, `rows`, `workingRows` and `finishedRows`. Each row contains an opaque revision token, an opaque link ID, validated local session ID, single-line title, state (asked, stuck, blocked), activity time and pinned flag. For the lookalike rule, include a short sanitized folder basename only for rows whose titles collide at the agreed display limit. Define the same deterministic truncation for both clients and check actual fit on macOS. If the view truncates further and introduces a new collision, use the dashboard fallback. Replace invalid Unicode surrogates, collapse control characters and cap titles at 160 Unicode characters so a broken title cannot break decoding for every session. Keep the raw activity timestamp on the server without rounding. Return a short error code and no rows on failure. Reject malformed or duplicate relevant cards, invalid times, unknown schema and inconsistent counts before projecting. Check raw counts against raw lists before overlaying current state.

Rebuild visible rows from main, scheduled, working and corresponding hidden cards. Apply current pins, expired snoozes, dismissals and restorations, then sort and group as `index.html` does. Never add scheduled length to `counts.main`, which already includes it. Keep the server runnable under isolated Python 3.9 (`-I`). Test the projection against the existing page and scanner with shared synthetic cases. No new transcript reads or duplicate classification logic.

**Saved state.** A genuinely missing state file is normal before the first action. If an existing file cannot be read or decoded safely, return an unavailable result and refuse widget writes. This prevents overwriting stored choices with an empty state. Keep the existing browser fallback unchanged.

**Open.** Use a fixed app route containing only the row's link ID, a digest of the session ID that saves and server restarts leave alone (changed 2026-12-13, user's decision; it was the revision token). It is never accepted for an action. The host requests a fresh summary and requires exactly one match. Construct the existing `claude://claude.ai/epitaxy/` link using the validated ID. Never forward a supplied URL or resolve by row number. A session that has changed still opens; one that has left the list offers Open all. Open all uses `http://127.0.0.1:8790/#project=all&sub=all`, in the dashboard's installed Chrome app when there is one and the default browser otherwise (changed 2026-12-13, user's ask). Test cold launch and an already running host. A small host help view can explain setup and failures. Avoid a second dashboard.

**Change.** Add `POST /widget/action` with exactly `action` (snooze or dismiss) and `token`. Under the same `state_lock` as `/state`, re-read the latest valid scan and saved state, recompute eligible rows, reject missing, changed, hidden or pinned targets, then reuse `apply_action`, `prune` and atomic `write_state`. Derive the snooze deadline or the exact dismissal timestamp on the server. Confirm persistence before reporting success. Return a minimal acknowledgement, then let the intent finish and the provider fetch again. A new scan can arrive concurrently. The comparison covers the latest complete scan read before the write, never activity the scanner has yet to observe.

**Revision check.** The planned implementation uses a per-server random key and a keyed digest of the session ID, activity timestamp, state, title, question, section, pin and a saved-state revision. Keep inputs private. Exclude scan time so unchanged rows survive routine scans. Increment the revision on each successful state write, including dashboard writes. A restart changes the key. This conservative choice may require a refresh after an unrelated edit, but prevents replay after restore. A stale token produces 409 with no write, unavailable data 503. On success refetch before showing the effect. Do not retry mutations automatically. Keep only a temporary non-sensitive outcome code in the extension for feedback on reload. No stored titles or IDs for that feedback.

## Security

| Protection | How and when to verify |
| --- | --- |
| Restrict access | Phase 1 proves sandboxed access to the fixed loopback origin with minimal network permissions. No Full Disk Access, Accessibility, Automation, shared folders, broad transport exception, remote service, proxy forwarding or redirects. |
| Preserve browser defenses | Phases 2 and 4 retain the Host allowlist, required matching Origin on POST, JSON-only requests, 2 KB limit, no CORS, security headers and no-store. Verify the native request can send the exact expected Origin. Fail closed if it cannot. Reject unknown actions, fields, malformed tokens and URL-based mutations. |
| Limit trust | The existing service assumes trusted local processes on this single-user Mac. Host and Origin protect against browser-origin attacks. A native process can set headers. The token checks freshness and scope. Local user authentication remains outside this threat model. Never relax the existing state or reply guards. |
| Minimize data | Phases 2–5 use ephemeral, bounded requests, plain text, fixed URL destinations and generic errors. Keep real titles, IDs, tokens, bodies and paths out of logs, analytics, screenshots and synced files. A row link carries only an opaque link ID to the host. Only the validated local desktop link gets a session ID. Use the existing local ignored data directory only for existing app data. |
| Guard wrong actions | Phase 4 tests tampered, replayed and concurrent requests, stale scanner, newly pinned sessions and mismatched versions. Never invoke the reply route, type into another app or write to the desktop app's files. |

Additional recommendations are the revision check, redaction and rejection of redirects. No accounts, password handling, database, uploads, AI service, MCP connection at runtime, external dependencies or public deployment. Those checklist groups do not apply. Recheck the design against actual entitlements, network requests and logs before local use.

## Phased roadmap

Every phase depends on the preceding checkpoint. Each starts with tests or a measurable feasibility check, ends with verification, fresh review and one fix pass, and pauses for the user's check. Record rulings, deferred items, evidence and status here. Phases 1–4 are done; phase 5 is done, Checkpoint 5 passed; automatic refresh and sleep and wake are still unobserved.

### 1 · Prove the native path with fictional data

- After plan confirmation, save the server source for rollback as described in Phase 5. Create an optional `macos/Sessionbell.xcodeproj` with a minimal host, widget extension and isolated test target. Use this Mac as the target. Observed macOS 27.2 and Xcode 27.0. Check local signing identity, entitlements and the installed build before relying on them.
- Use an isolated fake service and fixture-only debug target. Verify gallery discovery, a large widget with five distinct row links, two adjacent action buttons per row and refresh. Prove a safe GET and guarded dummy POST with the host closed. No production state access.
- **Exit** — demonstrate the correct row and button are selected, the extension can send the required headers and a manual refresh changes the fixture. If signing, layout or loopback access fails, resolve that constraint before touching the real server. Never silently add broad privileges.

### 2 · Deliver a trustworthy summary

- Add the read contract and validation in `server.py`, synthetic vectors in `tests/fixtures/widget/`, and tests in `tests/test_widget.py` and `tests/test_page_rule.py`. Preserve existing clients and isolate test roots.
- Exercise 0, 1, 5 and 6+ items, all states, same-folder grouping, same-name folders across projects, scheduled overflow, pin, hidden restore, expired snooze, missing versus unreadable state, a damaged title, future timestamps and a stopped scanner. Check that prohibited fields never cross the boundary.
- **Exit** — both Python versions give the same visible totals and first five IDs as the all-projects page for each healthy case. The page comparison must actually run with Node. All unhealthy cases show a diagnostic.

### 3 · Build the usable list and navigation

- Implement the provider, summary decoder, layout B, refresh intent and host routing under `macos/`. Keep mutations disabled until Phase 4. Use invented content for previews, offline states and screenshots. Test navigation through a fake opener.
- Check dark, light, tint, reduced transparency, VoiceOver, long Unicode names, simultaneous equal titles, equal folder basenames, titles that differ only after truncation and clipped targets. Prove ambiguous rows cannot accidentally trigger a hide action. Simulate delayed timelines, sleep and wake, empty results and recovery. Confirm Open all overrides a saved project filter on a new dashboard load.
- **Exit** — five normal rows fit, every title resolves to its own session, refresh reads a fresh fixture with the host closed, and a delayed update never presents an undated all-clear. This is the first usable milestone.

### 4 · Enable Snooze and Dismiss

- Implement the checked action route, intent buttons and outcome feedback. Add state-race tests in `tests/test_widget.py`, regression cases in `tests/test_state.py` and native intent tests. No dashboard state schema change.
- Verify exactly one successful save for two rapid clicks, one-hour expiry, dismissal until activity advances, dashboard Show again, old tokens after restore, a new pin, a changed question, server restart, failed disk write and lost acknowledgement. Check invalid Host, missing or foreign Origin, malformed input, unsupported methods and size limits. Recheck unchanged `/reply` behavior with fakes.
- **Exit** — both views converge on the same saved result on their next successful load, the sixth session fills an opening, stale actions cannot hide newer work already scanned, and no widget action can unpin or send a reply.

### 5 · Verify on this Mac and document removal

- Run `python3 -B -m unittest` and `/usr/bin/python3 -B -m unittest`. Build and test the signed Mac targets with isolated test data and DerivedData outside Dropbox. Record the exact scheme, commands and executed test counts. Verify the embedded extension signature and rule out a stale same-bundle-ID copy.
- Check a release build outside Xcode with synthetic data. Record manual versus automatic refresh times, host closed, relaunch after sleep, server loss and recovery, removal and re-add. Never screenshot Notification Center with personal content. Agents compare live counts only. The user verifies real row destinations and any real action.
- Document optional setup, verified system labels, title exposure, limitations, restoration, and removal in `README.md` and `AGENTS.md`. Plan a controlled restart of the installed server when adopting changed Python code. No second production server. Removing the widget and optional host leaves both existing agents and all dashboard data intact. Before the first code change, save a private copy of the original server source outside Dropbox. For rollback, revert only the widget changes against that copy, preserve any intervening edits and restart the server.
- **Exit** — user confirms normal operation in Notification Center. Dashboard, PWA, notifications and existing login setup still work independently.

## Review focus and status

| Risk to the user | Owning phases | Status |
| --- | --- | --- |
| Cannot add or interact with the widget on this Mac | 1 | Passed with the demo widget (2026-12-13) |
| Wrong count, missing session or false zero | 2, 3 | Server side checked; widget side pending |
| Wrong session opens or a private title leaks | 2, 3, 5 | Pending |
| Old click hides new work or removes a pin | 4 | Pending |
| Unexpected delays or removal breaks the dashboard | 3, 5 | Pending |

### Phase 1 record (2026-12-13)

**Measured.**

- Mac: macOS 27.2.1, Xcode 27.2, **no code-signing identity** (`security find-identity` shows 0). Builds are signed to run locally.
- Before changes: 280 tests OK on Python 3.14.7 and 3.9.6; Node 26.7.0. After: 281 OK on both. Mac tests 1 of 1. Demo and Release builds succeed, signatures verify.
- Fake service on 8793: two reads with an advancing scan time, 6 need you, 2 working, 5 rows, loopback only, no contact with 8790, a second start refused.
- Entitlements of both optimized builds: sandbox and outgoing network only. The Release build contains no demo port, URL scheme or probe code.
- A sandboxed command-line build of the widget's network code, with the widget's entitlements, read the fake list and posted one action the service accepted. This is not the extension itself.

**Gallery (user, 2026-12-13).** "Sessionbell Demo" is in Edit Widgets, signed to run locally: no Apple ID or signing identity needed so far. The extension itself then read the fake list once (`/probe`), so its sandboxed loopback access works. The "purging instead because we shouldn't cache it" log line was a false alarm.

**Checkpoint 1 passed (user, 2026-12-13).** In Notification Center the titles opened the matching row in the demo app, the clock and × removed only their own row, ↻ changed the scan time, and the buttons worked with the app quit without opening it. The fake service's side agrees: 8 reads, 3 actions accepted from the extension, none rejected.

**Rulings.**

- The fake service also answers `GET /probe` (read count, rejected count, made-up ids acted on): the only evidence of what the widget sent, since request logs are off.
- FixtureRelease and Release drop the debugger entitlement that local signing would add.
- The test run builds only the tests: building the app too registered a second demo widget.
- No branch or commits, as the plan says.

**Deferred.** No test compares the bundle ids and URL scheme with `Environment.swift` or checks a Release build (Task 10 checks by hand). The probe's networking ignores results and has no redirect or size limits: Tasks 5 and 9 replace it, never reuse it. The test target needs a Resources phase in Task 5.

### Phase 2 record (2026-12-13)

**Built.** `GET /widget.json` in `server.py`: strict reads of the scan and saved choices, the page's All-projects order, five rows with per-run tokens, and no other data. The browser's routes answer as before. The fake service on 8793 is now the real server on a throwaway made-up copy, with a stand-in for the action route until Phase 4.

**Measured.**

- 295 tests OK on Python 3.14.7 and 3.9.6, none skipped. `server.py --help` runs under `-I`.
- Server and page (Node) give the same first five ids, total and working count in 305 generated cases and the fixtures. Breaking the order on purpose made the comparison fail.
- Live on made-up data: the dashboard (shared Playwright browser) and the route agreed, before and after restoring and pinning (6 need you, then 7; 2 working), with no console messages.
- The strict reader accepts this Mac's real scan (checked by counts only).

**Review.** One important finding, fixed: titles differing only by invisible characters were not treated as lookalikes.

**Rulings.** Unknown state versions or card sections, a time later than the clock, and one session listed twice all give "unavailable". An unexpected error answers "unavailable" and logs only its type. A broken `state.json` is still read forgivingly by the dashboard's own save, as before; Phase 4's action must use the strict reader.

**Deferred.** Folder names that differ only after 24 characters give the same label: Task 6 must treat equal labels as ambiguous, and compare titles with invisible characters removed.

### Phase 3 record (2026-12-13)

**Built** (on a second Mac: macOS 27.2, Xcode 27.0, Node 22.20.0). The widget reads `GET /widget.json` (3 s, 32 KiB, no redirects, proxy, cache or cookies), refuses doubtful data, shows layout B, marks a list as old after five minutes, and the host follows row and dashboard links. Snooze and Dismiss keep their places as dimmed glyphs that do nothing. A Release build now reads the real server (read only). The Phase 1 probe is gone.

**Measured.**

- Mac tests 19 of 19; 295 Python tests OK on 3.15.2 and 3.9.6, none skipped. Demo and Release build; both carry only the sandbox and outgoing-network entitlements; the Release binaries have no demo port, scheme or recorder.
- Synthetic renders of seven states, light and dark, match layout B (drawn outside WidgetKit, at an assumed 344×360).
- The demo app followed a cold and a warm row link and re-read the fake list each time.
- A new dashboard load of `#project=all&sub=all` selected All over a saved project filter, with no console messages.

**Not yet checked** (needs Notification Center): five rows at the real widget size, every link and Refresh from the gallery widget, sleep and wake, a delayed refresh, tint, reduced transparency, Increase Contrast, VoiceOver and redaction. No automatic refresh has been observed.

**Checkpoint 3 passed (user, 2026-12-13),** answering the check in Notification Center: five rows, each title's address, Open all, Refresh with the app quit, the older-list state and the unavailable state. The appearance, accessibility and sleep items above were not part of it and stay open.

**Review.** One important finding, fixed: a folder name judged distinct could be cut again on screen.

**Rulings.** A like-titled group with any folder missing gets the dashboard link for the whole group. Waiting time reads as on the page ("waiting 8m"). The Release host closes its window after handing off a link (unverified until Phase 5).

**Deferred.**

- Until Phase 4, a click on the dimmed clock or × (or the pin) falls through to the widget's link and opens the dashboard.
- A row's VoiceOver label isn't marked privacy-sensitive, and icon labels don't name their session.
- The timeline doesn't special-case previews (the gallery uses the snapshot, which does).
- Phase 5 must check the Release close-after-open path, including two quick clicks; the failure message names a session even when only the dashboard failed to open.
- Blank-looking characters outside category Cf still defeat the lookalike check, on the server too.
- Phase 4 must never draw working buttons for the made-up gallery rows.

### Phase 4 record (2026-12-13)

**Built.** `POST /widget/action` saves one Snooze (one hour) or Dismiss for the row a token names, checked and saved under one lock. The clock and × are now buttons; they run in the extension, send once, and the list reloads after the answer. A refused click says "Session changed. Refresh."; an answer that is lost or unclear says "Couldn’t confirm. Refresh to check." once. No row is removed before the server says so. The gallery's made-up rows, older lists and pinned or look-alike rows have no working buttons. The fixture's stand-in route is gone: the demo uses the real one on a throwaway copy.

**Measured.**

- 300 Python tests OK on 3.15.2 and 3.9.6; Mac tests 23 of 23; Demo and Release build. The Release app has only the sandbox and outgoing-network entitlements and no demo port or scheme.
- The widget's own client code against the fake service: of two simultaneous snoozes one saved and one was refused; the sixth row moved up; a reused token was refused.
- Show again on the fake dashboard put the snoozed session back in the widget's list, with no console errors.

**Checkpoint 4 passed (user, 2026-12-13),** on the demo widget in Notification Center: the clock and × each removed a row, moved another up and lowered the total, also with the app quit.

**Not yet checked** by hand: two quick presses in Notification Center and which message shows last. Expiry and a failed save are covered by tests only.

**Review.** No critical or important finding, so no fix pass.

**Rulings.** Only a 409 is "changed"; every other failure, 503 included, is "couldn’t confirm". The failure note lives one minute in the extension's own settings and names no row.

**Deferred.**

- A second press before the list reloads is refused, even on another row, and can leave "Session changed. Refresh." after the first press worked.
- A 503 means nothing was saved, but reads "Couldn’t confirm", and can hide "The last scan is late" until the next refresh.
- Python and Swift fold letter case differently; an exotic pair could get buttons the server always refuses. Nothing wrong can be saved.
- The data folder isn't flushed after the state file is replaced (shared with the dashboard's own saves).
- The pin, and the empty space where an older list had buttons, still open the dashboard.
- The project file lists `Intents.swift` twice (harmless).
- The dashboard's running server needs a restart to get the new route (Phase 5).

### Phase 5 record (2026-12-13)

**Done** (on MBR16 M4, the second Mac). The dashboard server was restarted and serves both widget routes. The Release app is in `~/Applications/Sessionbell.app`, the only real widget registered, beside the demo. README and AGENTS.md describe adding, using and removing it.

**Measured.** 300 Python tests OK on 3.15.2 and 3.9.6, none skipped, Node parity included; Mac tests 23 of 23; Debug, FixtureRelease and Release build without warnings. Signatures verify; both Release targets have only the sandbox and outgoing-network entitlements, port 8790, the `sessionbell` scheme and nothing from the demo. Server: `/widget.json` went from 404 to 200, loopback only; checked by status codes alone. Rollback rehearsed on a scratch copy without data: with the pre-widget `server.py`, only the widget's own 6 tests of 284 fail.

**Difference found.** This Mac's login agents still use the old labels (`local.sessions-attention.*`), so the plan's restart command was run with those. Later the same day the user ran `install.sh`: the agents now have the current labels, and both widget routes answer.

**Review.** One important finding, fixed on the user's word: a title link stopped working after any save (the dashboard's included) or a server restart, until the widget reloaded. Links now carry their own ID (`openId`, see Open above); buttons keep the revision token. Test-first; then 301 Python tests on both versions, 24 of 24 Mac tests, Demo and Release builds, the server restarted and the app reinstalled. Three documentation gaps were fixed too.

**Not yet checked** (needs Notification Center): everything on the real widget, automatic refresh (none observed), sleep and wake, reinstall, a server outage, and the system label "Remove Widget". The widget removal itself was not rehearsed.

**After the user tried it** (same day). Two asks, both built test-first: working rows (see Approved behavior) and Open all in the installed web app. 302 Python tests on both versions, 28 of 28 Mac tests, Demo and Release builds; server restarted and app reinstalled; on real data, counts only, both working sessions have rows. Reviewed by the builder only, no fresh reviewer. The user confirmed that `open -a` with the web app and the address opens it there; the same from the widget's app is **not yet checked**.

**Checkpoint 5 passed (user, 2026-12-13):** "yes it works" on the real widget. A session that started working after the widget's last reload is missing until it reloads; macOS decides when.

**Finished rows** (same day), built test-first: 304 Python tests on both versions, 29 of 29 Mac tests, Demo and Release builds; server restarted and app reinstalled. Reviewed by the builder only. The widget now reads Quieter and Caught up cards, so an unexpected one there makes it show "unavailable".

**Deferred.** Right after wake, "The last scan is late" can stay up to five minutes, until the next reload or Refresh.

**Left to the builder.** Final target and bundle identifiers, local signing selection, file organization within the proposed targets, SF Symbols, typography adjustments and test harness. Return for review if an extra resident process, wider permissions or a change to the chosen interactions becomes necessary.

## Sources and project rules

- [AGENTS.md](../AGENTS.md) §§ Public name, Rules, Timers, Scanner, Server and page, Running at login, Folder pills, Pinned, Reply bar, Installed app. Local-only behavior, no Git commands, privacy and single-writer rules. [Handoff](../handoff/handoff.html) §§ 3–9 and 12–16 and [roadmap](./roadmap.md) §§ Global constraints, Review focus and Every phase define existing behavior and checkpoints.
- `~/.codex/AGENTS.md` §§ Always, Rules and Read first. Keep generated output outside Dropbox or mark each generated folder ignored on creation and recreation. Use the shared Playwright profile only for browser previews. No commits or pushes.
- `~/Dropbox/Configs/claude/.claude/guides/` — `security-guidelines.md` §§ In every plan, App checklist and AI tools and API gateways. `coding-guidelines.md` §§ 1–4 for scope and measurable tests. `ui-design.md` §§ 1–6 and 8 for native controls, hierarchy, contrast, states and recovery.
- `../general-app-knowledge/docs/` from the project root — `design-creation-workflow.md` §§ 2–5 and `designing-a-new-app.md` § The order for reusing the existing design and settling one size first. `macos-sandbox-protected-folders.md` §§ Two separate locks and Several copies for access and installed-copy checks. `macos-ui-automation-and-claude-desktop.md` § The Claude desktop app from outside for the existing open link. `macos-notarization.md` § Verify before publishing for signature verification only. `macos-app-ui-labels.md` § Do this instead for local setup labels.
- `../general-video-knowledge-base/docs/` — `big-project-workflow.md` §§ 1, 3–5 for contracts, phase checks and review. `app-development-lessons.md` §§ macOS app shell, Capture and import and Xcode, XcodeGen and tests for native behavior and test isolation. Project rules override generic repository advice.
- `~/.agents/skills/superpowers/brainstorming/SKILL.md` §§ Size the Work and The Written Design. Design approval precedes the detailed implementation plan. The user requires a separate plan confirmation before work starts.
